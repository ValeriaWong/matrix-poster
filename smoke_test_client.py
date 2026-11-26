#!/usr/bin/env python3
"""Smoke-test the matrix-poster MCP server with a real MCP client.

Uses the official mcp SDK (from the gpu-queue harness venv) ClientSession
+ stdio_client. Never imports mcp_server and never calls its functions
in-process. Calls, in order: initialize, tools/list, then:
  list_platforms, list_articles,
  prepare_post(modelscope, mip-gaussian-v2),
  prepare_post(infoq, mip-gaussian-v2),
  prepare_post(modelscope, adp3-model-api)  -> expect refusal (draft-todo),
  prepare_post(modelscope, adp3-model-api, allow_unfinished=true),
  post_status(csdn), post_status(infoq).
Saves a human-readable log to mcp-smoke-log.txt next to this script.
Run:  <harness venv python> smoke_test_client.py
"""
import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
VENV_PY = "/home/hatch/workspace/modelscope-drafts/gpu-queue-harness/.venv/bin/python"
LOG = os.path.join(HERE, "mcp-smoke-log.txt")

lines = []


def log(s):
    lines.append(s)
    print(s)


async def main():
    params = StdioServerParameters(
        command=VENV_PY,
        args=[os.path.join(HERE, "mcp_server.py")],
        env=dict(os.environ),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            log("INITIALIZED server=%s version=%s"
                % (init.server_info.name, init.server_info.version))
            listed = await session.list_tools()
            names = [t.name for t in listed.tools]
            log("TOOLS/LIST: %s" % names)
            # FastMCP advertises tool_<funcname>; map task names onto them.
            want = {"list_platforms": None, "list_articles": None,
                    "prepare_post": None, "post_status": None}
            for n in names:
                for k in want:
                    if n == k or n == "tool_" + k:
                        want[k] = n
            log("NAME MAP (task name -> advertised name): %s" % want)
            assert all(want.values()), want

            async def call(task_name, args):
                real = want[task_name]
                r = await session.call_tool(real, args)
                return r

            def text_of(r):
                return "".join(c.text for c in r.content if hasattr(c, "text"))

            r = await call("list_platforms", {})
            plats = json.loads(text_of(r))
            log("list_platforms: %d platforms: %s"
                % (len(plats["platforms"]),
                   [p["id"] for p in plats["platforms"]]))
            assert len(plats["platforms"]) == 13
            assert plats.get("image_hosting", {}).get("github_repo") == "ValeriaWong/ImageHosting"
            assert plats["image_hosting"]["jsdelivr_base"].startswith("https://cdn.jsdelivr.net/gh/")

            r = await call("list_articles", {})
            arts = json.loads(text_of(r))
            log("list_articles: %d articles: %s"
                % (len(arts["articles"]),
                   [a["id"] for a in arts["articles"]]))
            assert len(arts["articles"]) == 6  # 5 + cross-chat part2 (二）

            r = await call("prepare_post",
                {"platform": "modelscope", "article": "mip-gaussian-v2"})
            p = json.loads(text_of(r))
            log("prepare_post(modelscope, mip-gaussian-v2): title=%r tags=%s "
                "body_chars=%d editor=%s warnings=%s"
                % (p["title"], p["tags"], p["body_chars"],
                   p["editor_url"], p["warnings"]))
            assert p["title"] == "mip-gaussian-l1c 移植 ROCm 详解（一）"
            assert p["tags"] == ["AMD GPU激励计划"]
            assert p["body_markdown"].startswith("# mip-gaussian-l1c")
            assert p["body_chars"] == len(p["body_markdown"]) > 8000
            # Images: the 2 macaron figures are not in the hosting repo yet.
            assert p["image_cdn_urls"] == []
            assert p["images_pending_upload"] == ["compare-chart-macaron.png", "workflow-macaron.png"]
            assert any("IMAGE NOT IN HOSTING" in w for w in p["warnings"])
            assert any("compare-chart-macaron.png" in w for w in p["warnings"])

            r = await call("prepare_post",
                {"platform": "infoq", "article": "mip-gaussian-v2"})
            p2 = json.loads(text_of(r))
            log("prepare_post(infoq, mip-gaussian-v2): title=%r tags=%s "
                "deadline=%s warnings=%s"
                % (p2["title"], p2["tags"], p2["deadline"], p2["warnings"]))
            assert p2["tags"] == ["月更"]
            assert p2["deadline"] == "2026-11-30"
            assert any("NOT READY" in w for w in p2["warnings"])

            r = await call("prepare_post",
                {"platform": "modelscope", "article": "adp3-model-api"})
            p3 = json.loads(text_of(r))
            log("prepare_post(modelscope, adp3-model-api): %s" % p3)
            assert "error" in p3 and "not ready" in p3["error"]

            r = await call("prepare_post",
                {"platform": "modelscope", "article": "adp3-model-api",
                 "allow_unfinished": True})
            p4 = json.loads(text_of(r))
            log("prepare_post(modelscope, adp3-model-api, allow_unfinished): "
                "warnings=%s body_chars=%d" % (p4["warnings"], p4["body_chars"]))
            assert any("UNFINISHED" in w for w in p4["warnings"])

            r = await call("prepare_post",
                {"platform": "juejin", "article": "adp2b-cross-chat"})
            p5 = json.loads(text_of(r))
            log("prepare_post(juejin, adp2b-cross-chat): title=%r "
                "image_cdn_urls=%d pending=%s warnings=%s"
                % (p5["title"], len(p5["image_cdn_urls"]),
                   p5["images_pending_upload"], p5["warnings"]))
            # Part （一） 8 images are all in the hosting repo with jsDelivr
            # URLs; part （二） images live in the separate
            # adp2b-cross-chat-part2 article entry, not here.
            assert len(p5["image_cdn_urls"]) == 8
            assert all(u.startswith("https://cdn.jsdelivr.net/gh/ValeriaWong/ImageHosting@main/")
                       for u in p5["image_cdn_urls"])
            assert len(p5["images_pending_upload"]) == 0
            assert not any("IMAGE NOT IN HOSTING" in w for w in p5["warnings"])
            # Part （二） is its own article: 0 in hosting, 8 pending upload.
            r = await call("prepare_post",
                {"platform": "juejin", "article": "adp2b-cross-chat-part2",
                 "allow_unfinished": True})
            p5b = json.loads(text_of(r))
            log("prepare_post(juejin, adp2b-cross-chat-part2, allow_unfinished): title=%r "
                "image_cdn_urls=%d pending=%d"
                % (p5b["title"], len(p5b["image_cdn_urls"]),
                   len(p5b["images_pending_upload"])))
            assert p5b["title"] == "串聊是怎么发生的：agent第一视角的真实回放（二）"
            assert len(p5b["image_cdn_urls"]) == 0
            assert len(p5b["images_pending_upload"]) == 8
            assert any("IMAGE NOT IN HOSTING" in w for w in p5b["warnings"])
            # No image address is a Muse temporary link or a local path
            # (the image_hosting rule text itself mentions muse.ai as a
            # prohibition, so check the URLs and body, not the whole payload).
            assert all("muse.ai" not in u for u in p5["image_cdn_urls"])
            assert "muse.ai/files" not in p5["body_markdown"]
            assert "images/" not in " ".join(p5["image_cdn_urls"])

            r = await call("post_status", {"platform": "csdn"})
            s = json.loads(text_of(r))
            log("post_status(csdn): %s" % s)
            assert s["status"] == "blocked"

            r = await call("post_status", {"platform": "infoq"})
            s = json.loads(text_of(r))
            log("post_status(infoq): %s" % s)
            assert s["status"] == "waiting-approval"

            r = await call("post_status", {"platform": "juejin"})
            s = json.loads(text_of(r))
            log("post_status(juejin): %s" % s)
            assert s["status"] == "published"
            assert "7712251279539552290" in (s["status_note"] or "")

            log("SMOKE TEST PASSED: all assertions held")

    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
