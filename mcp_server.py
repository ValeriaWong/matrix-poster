#!/usr/bin/env python3
"""MCP server for the one-click posting matrix (prepare only, never posts).

Reads matrix.json (the single source of truth) plus the article draft
files under ~/workspace/modelscope-drafts/ and exposes four tools so a
later MCP client can prepare a post in one call:

  - list_platforms(): every platform with activity/deadline/reward/tags/
    editor URL/status, plus the image_hosting config.
  - list_articles(): every article with title/file/status/status_note,
    plus its images as structured entries (file/cdn_url/status).
  - prepare_post(platform, article): title + full body markdown + tags +
    category + editor URL + editor note + status warnings + the article's
    image CDN addresses (jsDelivr for images already in the hosting repo).
    Tags are resolved per (article x platform) from the article's
    tags_by_platform override; only a missing override falls back to
    the platform default tags (with a warning), and an explicit empty
    override means "no applicable activity" with its reason.
    Images not yet in the hosting repo are listed as needs-upload with an
    explicit warning — their local relative paths are never returned as
    usable addresses, and no CDN URL is invented for them. The caller
    (human or browser agent) pastes these into the platform editor.
    Refuses articles whose status is draft-todo (real measurements not
    done yet) unless the caller passes allow_unfinished=true — and then
    the TODO warning is still included in the payload.
  - post_status(platform): the platform's current status and published URL.

Image hosting (Allen 2026-11-26): every article image goes to the public
GitHub repo ValeriaWong/ImageHosting and is referenced in content
communities by its jsDelivr URL
(https://cdn.jsdelivr.net/gh/ValeriaWong/ImageHosting@main/<file>).
The Gitee mirror (ValeriaWong/ImageHosting) is the backup — its raw
links display when opened directly but break inside the Juejin editor
preview, so they are not the first choice. Never use Muse temporary
links (muse.ai/files/...) or local relative paths as image addresses.

Tags are per (article x platform) (Allen 2026-11-26: "can publish" means
publish to every platform in the matrix, and each article must carry
that platform's activity tag). Each article's tags_by_platform covers
all 13 platforms: an activity tag where one applies, otherwise an
explicit empty list + reason. prepare_post uses the article's override
for the platform first; only when an article has NO override entry for
a platform does it fall back to the platform default tags — and it
warns loudly when it does. An explicit empty list is a deliberate
decision (no applicable activity), never a silent fallback: e.g. the
cross-chat article is NOT an AMD practice post, so on ModelScope it
must never carry the "AMD GPU激励计划" tag.

This server never logs in, never registers, never publishes, never pays.
Run:  <venv python> mcp_server.py   (stdio transport)
The mcp package lives in the gpu-queue harness venv:
  ~/workspace/modelscope-drafts/gpu-queue-harness/.venv/bin/python
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MATRIX = os.path.join(HERE, "matrix.json")
WORKSPACE = "/home/hatch/workspace"

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    try:
        from mcp.server.mcpserver import MCPServer as FastMCP
    except ImportError:
        FastMCP = None

mcp = FastMCP("matrix-poster") if FastMCP else None


def _matrix():
    with open(MATRIX, encoding="utf-8") as f:
        return json.load(f)


def _platform(platform_id):
    m = _matrix()
    p = next((x for x in m["platforms"] if x["id"] == platform_id), None)
    if p is None:
        raise ValueError("unknown platform: %s (see list_platforms)" % platform_id)
    return p


def _article(article_id):
    m = _matrix()
    a = next((x for x in m["articles"] if x["id"] == article_id), None)
    if a is None:
        raise ValueError("unknown article: %s (see list_articles)" % article_id)
    return a


def _body(article):
    path = os.path.join(WORKSPACE, article["file"])
    with open(path, encoding="utf-8") as f:
        return f.read()


def _image_info(article):
    """Normalize an article's images into structured entries.

    Each entry: {"file", "cdn_url" (jsDelivr, only when in-hosting),
    "status": in-hosting / needs-upload / external, "part" (optional)}.
    A legacy plain-string entry is treated as needs-upload with no URL.
    Local relative paths are never usable addresses — they are only the
    local filename, for the uploader to find the file.
    """
    out = []
    for im in article.get("images") or []:
        if isinstance(im, dict):
            out.append({"file": im.get("file") or "",
                        "cdn_url": im.get("cdn_url"),
                        "status": im.get("status") or "needs-upload",
                        "part": im.get("part")})
        else:
            out.append({"file": str(im), "cdn_url": None,
                        "status": "needs-upload", "part": None})
    return out


def _tags_for(article, platform):
    """Resolve tags for one (article x platform) pair.

    Returns (tags, source, reason). Priority: the article's override in
    tags_by_platform[platform_id] first ("override"); only when the
    article has no override entry for this platform, fall back to the
    platform default tags ("platform-default") — the caller must warn
    about that fallback. An override with an empty list is deliberate
    (no applicable activity) and carries its reason.
    """
    overrides = article.get("tags_by_platform") or {}
    ov = overrides.get(platform["id"])
    if ov is not None:
        return (list(ov.get("tags") or []), "override",
                ov.get("reason") or "")
    return (list(platform.get("tags") or []), "platform-default", "")


def tool_list_platforms():
    m = _matrix()
    return {"updated": m.get("updated"), "honest_limit": m.get("honest_limit"),
            "image_hosting": m.get("image_hosting"),
            "tag_rule": m.get("tag_rule"),
            "platforms": m["platforms"]}


def tool_list_articles():
    m = _matrix()
    return {"articles": m["articles"]}


def tool_prepare_post(platform, article, allow_unfinished=False):
    p = _platform(platform)
    a = _article(article)
    warnings = []
    if a["status"] == "draft-todo" and not allow_unfinished:
        return {"error": "article not ready: %s" % a["status_note"],
                "article": a["id"], "status": a["status"],
                "hint": "pass allow_unfinished=true to get the payload anyway; the TODO warning stays attached"}
    if a["status"] == "draft-todo":
        warnings.append("UNFINISHED: " + a["status_note"])
    if p["status"] in ("blocked", "waiting-approval", "waiting"):
        warnings.append("PLATFORM NOT READY (%s): %s" % (p["status"], p["status_note"]))
    if not p.get("editor_verified"):
        warnings.append("EDITOR URL NOT VERIFIED: %s" % (p.get("editor_note") or ""))
    imgs = _image_info(a)
    hosted = [im for im in imgs if im["status"] == "in-hosting" and im["cdn_url"]]
    pending = [im for im in imgs if im["status"] == "needs-upload"]
    hosting = _matrix().get("image_hosting") or {}
    tags, tags_source, tags_reason = _tags_for(a, p)
    if tags_source == "platform-default":
        warnings.append("NO TAG OVERRIDE for this article x platform — fell back "
                        "to the platform default tags %s; verify before publishing, "
                        "the default may be for another article (e.g. an ADP tag on "
                        "a non-ADP post)." % (tags,))
    for im in pending:
        warnings.append("IMAGE NOT IN HOSTING (needs-upload): %s — no CDN URL yet. "
                        "Upload it to %s first, then use %s%s. "
                        "Do not paste the local path into an editor."
                        % (im["file"], hosting.get("github_repo", "ValeriaWong/ImageHosting"),
                           hosting.get("jsdelivr_base", "https://cdn.jsdelivr.net/gh/ValeriaWong/ImageHosting@main/"),
                           im["file"]))
    return {"platform": p["id"], "platform_name": p["name"],
            "account": p.get("account"),
            "article": a["id"], "title": a["title"],
            "body_markdown": _body(a),
            "body_chars": len(_body(a)),
            "tags": tags,
            "tags_source": tags_source,
            "tags_reason": tags_reason,
            "category": p.get("category") or "",
            "editor_url": p.get("editor_url"),
            "editor_note": p.get("editor_note") or "",
            "activity": p.get("activity") or "",
            "deadline": p.get("deadline"),
            "images": imgs,
            "image_cdn_urls": [im["cdn_url"] for im in hosted],
            "images_pending_upload": [im["file"] for im in pending],
            "image_hosting": hosting,
            "warnings": warnings,
            "note": "prepare only — paste title/body/tags into the editor yourself; this tool never posts"}


def tool_post_status(platform):
    p = _platform(platform)
    return {"platform": p["id"], "name": p["name"], "status": p["status"],
            "status_note": p.get("status_note") or "",
            "published_url": p.get("published_url"),
            "activity": p.get("activity") or "", "deadline": p.get("deadline"),
            "reward": p.get("reward") or ""}


if mcp is not None:
    mcp.tool()(tool_list_platforms)
    mcp.tool()(tool_list_articles)
    mcp.tool()(tool_prepare_post)
    mcp.tool()(tool_post_status)

if __name__ == "__main__":
    if mcp is None:
        print("mcp package not importable", file=sys.stderr)
        sys.exit(1)
    mcp.run()
