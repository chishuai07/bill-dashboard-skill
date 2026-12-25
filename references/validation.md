# 发布前验证：4 道闸门（全 0 才许交付）

「页面能打开」≠「数据渲染了」。以下闸门按序执行，任一 FAIL：修复后**从闸门 1 重跑**；不得把 FAIL 降级成交付说明里的一句备注。

## 闸门 1：JS 语法
把 HTML 中每段内联 `<script>` 抽出为临时 `.js`，逐个 `node --check`。
```bash
python3 - <<'EOF'
import re,pathlib
h=pathlib.Path('看板.html').read_text(encoding='utf-8')
for i,m in enumerate(re.finditer(r'<script[^>]*>(.*?)</script>',h,re.S)):
    pathlib.Path(f'/tmp/seg{i}.js').write_text(m.group(1),encoding='utf-8')
EOF
for f in /tmp/seg*.js; do node --check "$f" || echo "FAIL $f"; done
```

## 闸门 2：静态作用域扫描
抓「删了个 helper 结果整页空白」——`node --check` 抓不到未定义引用。检查所有 `onclick=/addEventListener` 里调用的函数名、所有 `getElementById('x')` 对应的 id 是否真实存在于 HTML。可用简单脚本：收集 `function 名` 与 `const 名=` 定义集，扫描调用集，差集即嫌疑；逐个确认。

## 闸门 3：真实浏览器逐模块断言（核心）
用无头/真实 Chrome（playwright / puppeteer / CDP）加载页面，**逐模块**断言，不是只看「无报错」：
1. KPI 三卡数字非空、非 NaN，且 `主+单列==全量` 字符串成立；
2. 历年趋势：柱数量 == 账本年数；平均线元素存在；
3. 热力图：行数 == 出现过的类目数，非全空格；
4. 分类环形图 + 图例：图例行数 > 0；点击一个扇区/图例，下钻面板出现且行数 > 0；
5. **双视图切换器**：点击「单列/剔除」，断言可见列表内容确实变化（行数/首行金额不同），再切回；
6. 明细筛选：设年份=某年，断言行数变化且「共 N 条」同步；重置后恢复；
7. 快查抽屉：打开→有内容→Esc 关闭；
8. 收入/规划/大额/家人各节：行数 > 0；
9. 控制台零 error（warning 记录但不阻塞）；
10. 页面高度 > 阈值（防「渲染成空白页」假通过），无横向滚动条。
> 经验：数据晚于等待窗口会假失败——等待用 `load` + 显式断言轮询，不要固定 sleep 后一口咬定。

## 闸门 4：隐私/密钥扫描
自包含页面一切内容皆明文可见，任何人拿到文件就能读。扫描内联数据与代码：
- 正则抓：`1[3-9]\d{9}`（手机号）、`\d{15,19}`（卡号）、身份证 `\d{17}[\dXx]`、`token|secret|password|api[_-]?key`、内网主机/IP、本机绝对路径（`/Users/…`、`/home/…`）；
- 与用户确认脱敏口径（dashboard-spec §17）后再放行；
- 命中 ≠ 一定失败，但必须逐条解释去向。

## 断言脚本骨架
见 `templates/gen_dashboard.py` 尾部注释与 validation 示例；关键是**每个模块一条独立断言**，失败输出模块名，便于定位。

## 每轮交付报告口径
区分四种状态，不混谈：**账本已更新 / 看板已生成 / 已通过 4 闸门 / 已部署生效**。
