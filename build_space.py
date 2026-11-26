#!/usr/bin/env python3
"""Build space.html for the one-click posting matrix Space.

Reads matrix.json (single source of truth) + the six article draft
files and emits a self-contained HTML page with the data embedded.
Re-run after editing matrix.json or any draft.
Run:  python3 build_space.py   (writes space.html next to this script)
"""
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = "/home/hatch/workspace"

with open(os.path.join(HERE, "matrix.json"), encoding="utf-8") as f:
    matrix = json.load(f)

for a in matrix["articles"]:
    with open(os.path.join(WORKSPACE, a["file"]), encoding="utf-8") as f:
        a["body"] = f.read()

DATA = json.dumps(matrix, ensure_ascii=False)
PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>一键发帖矩阵</title>
<style>
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; margin: 0; padding: 20px; background: #f4f4f2; color: #222; line-height: 1.5; }
h1 { font-size: 22px; margin: 0 0 4px; }
.sub { color: #666; font-size: 13px; margin: 0 0 16px; }
.limit { background: #fff8e1; border: 1px solid #f0d48a; border-radius: 8px; padding: 10px 12px; font-size: 13px; margin-bottom: 16px; }
.hosting { background: #e8f0fe; border: 1px solid #aecbfa; border-radius: 8px; padding: 10px 12px; font-size: 13px; margin-bottom: 16px; }
.hosting a { color: #174ea6; }
label { font-weight: bold; font-size: 14px; }
select { font-size: 15px; padding: 8px; width: 100%; max-width: 640px; margin: 6px 0 4px; }
.article-note { font-size: 13px; color: #666; margin: 0 0 16px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 12px; }
.cell { background: #fff; border: 1px solid #ddd; border-radius: 10px; padding: 14px; }
.cell h2 { font-size: 17px; margin: 0 0 6px; }
.cell h2 a { color: #222; text-decoration: none; }
.badge { display: inline-block; font-size: 12px; padding: 2px 8px; border-radius: 20px; margin-bottom: 8px; }
.st-published-1 { background: #e6f4ea; color: #137333; }
.st-blocked { background: #fce8e6; color: #a50e0e; }
.st-waiting-approval, .st-waiting { background: #fef7e0; color: #7a4a00; }
.st-pr-open { background: #e8f0fe; color: #174ea6; }
.st-not-started { background: #f1f3f4; color: #5f6368; }
.cell dl { margin: 0 0 10px; font-size: 13px; }
.cell dt { color: #888; float: left; width: 64px; }
.cell dd { margin: 0 0 4px 64px; }
.cell dd a { color: #174ea6; }
.btns { display: flex; gap: 8px; flex-wrap: wrap; }
button, .open { font-size: 14px; padding: 8px 12px; border-radius: 6px; border: 1px solid #ccc; background: #fff; cursor: pointer; text-decoration: none; color: #222; display: inline-block; }
button.primary, .open.primary { background: #174ea6; color: #fff; border-color: #174ea6; }
button:disabled { opacity: .45; cursor: default; }
.copied { color: #137333; font-size: 13px; }
.payload { display: none; margin-top: 10px; }
.payload pre { background: #f6f6f6; border: 1px solid #e0e0e0; border-radius: 6px; padding: 10px; max-height: 260px; overflow: auto; font-size: 12px; white-space: pre-wrap; word-break: break-word; }
.warn { color: #a50e0e; font-size: 13px; }
.section { font-size: 15px; font-weight: bold; margin: 20px 0 8px; }
@media (prefers-color-scheme: dark) {
  body { background: #1f1f1f; color: #e8eaed; }
  .cell { background: #2d2d2d; border-color: #444; }
  .cell h2 a { color: #e8eaed; }
  .limit { background: #3a3000; border-color: #7a6500; }
  .hosting { background: #1a2a44; border-color: #2a4a7a; }
  button, .open { background: #2d2d2d; color: #e8eaed; border-color: #555; }
  .payload pre { background: #222; border-color: #444; }
  .sub, .article-note { color: #aaa; }
}
</style>
</head>
<body>
<h1>一键发帖矩阵</h1>
<p class="sub">数据来源 matrix.json（唯一事实来源），更新于 <span id="updated"></span>。奖励与截止日只写已核实的内容。</p>
<div class="limit" id="limit"></div>
<div class="hosting" id="hosting"></div>
<label for="article">选一篇要发的文章：</label>
<select id="article"></select>
<p class="article-note" id="article-note"></p>
<div class="section">发帖平台</div>
<div class="grid" id="grid"></div>
<div class="section">第二批（纯发帖，未开始）</div>
<div class="grid" id="grid2"></div>
<script>
const DATA = __DATA__;
const STATUS_LABEL = {"published":"已发","published-1":"已发 1 篇","blocked":"卡住","waiting-approval":"等审核","waiting":"等着","pr-open":"PR 已交","not-started":"未开始"};
document.getElementById('updated').textContent = DATA.updated || '';
document.getElementById('limit').textContent = '实话：' + DATA.honest_limit;
(function(){
  const h = DATA.image_hosting || {};
  const el = document.getElementById('hosting');
  el.textContent = '配图走图床：' + (h.rule || '') + ' 图床库：' + (h.github_repo || '') + '（公开）｜ jsDelivr：' + (h.jsdelivr_base || '') + '｜ 备用 Gitee 镜像：' + (h.gitee_repo || '') + '。' + (h.verified || '');
})();
function imgStats(a){
  const imgs = a.images || [];
  return { total: imgs.length,
    hosted: imgs.filter(function(im){ return im.status === 'in-hosting'; }),
    pending: imgs.filter(function(im){ return im.status === 'needs-upload'; }),
    external: imgs.filter(function(im){ return im.status === 'external'; }) };
}
const sel = document.getElementById('article');
DATA.articles.forEach(function(a, i) {
  const o = document.createElement('option');
  o.value = a.id; o.textContent = a.title + '（' + a.bytes + ' 字节）';
  sel.appendChild(o);
});
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function currentArticle(){ return DATA.articles.find(function(a){return a.id===sel.value;}) || DATA.articles[0]; }
function copyText(t, btn){
  const done = function(){ btn.textContent = '已复制'; setTimeout(function(){ btn.textContent = btn.dataset.label; }, 1500); };
  if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(t).then(done, function(){ fallbackCopy(t); done(); }); }
  else { fallbackCopy(t); done(); }
}
function fallbackCopy(t){
  const ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select();
  try { document.execCommand('copy'); } catch(e) {}
  document.body.removeChild(ta);
}
function render(){
  const a = currentArticle();
  const st = imgStats(a);
  const tagged = DATA.platforms.filter(function(p){ const ov=(a.tags_by_platform||{})[p.id]; return ov && ov.tags && ov.tags.length; }).length;
  document.getElementById('article-note').textContent = '状态：' + a.status_note + ' ｜ 草稿文件：' + a.file + (st.total ? ' ｜ 配图 ' + st.total + ' 张（已进图床 ' + st.hosted.length + ' 张，走 jsDelivr；待上传 ' + st.pending.length + ' 张' + (st.external.length ? '；站外引用 ' + st.external.length + ' 张' : '') + '）' : ' ｜ 无配图') + ' ｜ 标签按文章 × 平台定：' + tagged + ' 个平台有活动标签，其余为空（原因见各格）';
  [['grid', 'main'], ['grid2', 'second']].forEach(function(pair){
    const el = document.getElementById(pair[0]);
    el.innerHTML = '';
    DATA.platforms.filter(function(p){
      return pair[1] === 'main' ? p.group !== 'second-batch' : p.group === 'second-batch';
    }).forEach(function(p){
      const cell = document.createElement('div'); cell.className = 'cell';
      const badge = '<span class="badge st-' + p.status + '">' + (STATUS_LABEL[p.status] || p.status) + '</span>';
      const pub = p.published_url ? '<dt>已发</dt><dd><a href="' + p.published_url + '" target="_blank" rel="noopener">打开已发文章</a></dd>' : '';
      const act = p.activity_url ? '<a href="' + p.activity_url + '" target="_blank" rel="noopener">' + esc(p.activity) + '</a>' : esc(p.activity || '无活动');
      const dl = p.deadline ? p.deadline : '无';
      const reward = esc(p.reward || '无');
      // Tags are per (article x platform): the article's override first,
      // platform default only when the article has no override entry.
      const ov = (a.tags_by_platform || {})[p.id];
      const rtags = ov ? (ov.tags || []) : (p.tags || []);
      const tagText = rtags.length ? esc(rtags.join('、')) : '无';
      const tagWhy = ov ? esc(ov.reason || '') : '无该文章 × 平台的覆盖标签，沿用平台默认——发之前请核对';
      const warn = a.status === 'draft-todo' ? '<p class="warn">这篇稿子还没做完：' + esc(a.status_note) + '，现在发只能当草稿存着，不能当成品发。</p>' : '';
      const blocked = (p.status === 'blocked' || p.status === 'waiting-approval') ? '<p class="warn">' + esc(p.status_note) + '</p>' : '';
      const imgLine = st.total ? '<p style="font-size:12px;margin:0 0 10px">配图：' + st.hosted.length + ' 张已进图床（jsDelivr）' + (st.pending.length ? '，' + st.pending.length + ' 张待上传——先传图床再发' : '，全部已进图床') + '</p>' : '';
      cell.innerHTML = '<h2>' + esc(p.name) + '</h2>' + badge +
        '<dl><dt>活动</dt><dd>' + act + '</dd>' +
        '<dt>截止</dt><dd>' + esc(dl) + (p.deadline_note ? '（' + esc(p.deadline_note) + '）' : '') + '</dd>' +
        '<dt>奖励</dt><dd>' + reward + '</dd>' +
        '<dt>标签</dt><dd>' + tagText + '（' + tagWhy + '）' + (p.category ? ' ｜ 分类：' + esc(p.category) : '') + '</dd>' +
        '<dt>账号</dt><dd>' + esc(p.account || '待定') + '</dd>' + pub + '</dl>' +
        '<p style="font-size:12px;color:#888;margin:0 0 10px">' + esc(p.editor_note || '') + '</p>' +
        imgLine +
        warn + blocked +
        '<div class="btns">' +
        '<a class="open primary" href="' + p.editor_url + '" target="_blank" rel="noopener">打开编辑器</a>' +
        '<button data-label="复制标题" data-k="title">复制标题</button>' +
        '<button data-label="复制正文" data-k="body">复制正文</button>' +
        '<button data-label="复制标签" data-k="tags">复制标签</button>' +
        '<button data-label="复制图片地址" data-k="images"' + (st.hosted.length ? '' : ' disabled') + '>复制图片地址</button>' +
        '<button data-label="看正文" data-k="view">看正文</button>' +
        '</div><div class="payload"><pre></pre></div>';
      cell.querySelectorAll('button').forEach(function(btn){
        btn.dataset.label = btn.textContent;
        btn.addEventListener('click', function(){
          const k = btn.dataset.k;
          if (k === 'title') copyText(a.title, btn);
          else if (k === 'body') copyText(a.body, btn);
          else if (k === 'tags') copyText(rtags.join(' '), btn);
          else if (k === 'images') copyText(st.hosted.map(function(im){ return im.cdn_url; }).join('\n'), btn);
          else if (k === 'view') {
            const pay = cell.querySelector('.payload');
            pay.style.display = pay.style.display === 'block' ? 'none' : 'block';
            pay.querySelector('pre').textContent = a.body;
          }
        });
      });
      el.appendChild(cell);
    });
  });
}
sel.addEventListener('change', render);
render();
</script>
</body>
</html>
"""
PAGE = PAGE.replace("__DATA__", DATA)
with open(os.path.join(HERE, "space.html"), "w", encoding="utf-8") as f:
    f.write(PAGE)
print("wrote space.html (%d bytes), %d platforms, %d articles"
      % (len(PAGE), len(matrix["platforms"]), len(matrix["articles"])))
