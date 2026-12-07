# 皮革鞣制台 · cc-leathertan-lab

其他垂类 · 皮革鞣制台（从零新建，禁同皮换骨）。

- 端口：**14600**
- 栈：litestar
- 导航壳：left / 主题 tanbark
- 主链：生皮点收 → 浸灰脱毛 → 软化浸酸 → 鞣制转鼓 → 中和复鞣 → 染色加脂 → 干燥定型 → 出厂鞣制签
- 登录：`dispatcher` / `leathertan`；`observer` / `leathertan`
- 禁同骨：轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝
- 15 切口：`题库/leathertan_15切口规划_20261206.md`

## LT-15 三账放证门闩（工程形态甲）

- 三账同源：`backend/services/ledger3.py` 跨表联读 **铬滴定账 / 复鞣渗透账 / 烘干含水账**，
  放证、签章终审、合账附页、客商占验、收皮台完工徽只认这一份判定。
- 放证口：`POST /api/certs/issue`（`drum_no`、`grade`、可选 `cert_no`）。
  任一账有洞 → `BEGIN IMMEDIATE` 事务整笔回撤，证码不涨，洞项进 `cert_issue_archive`（只读、禁外发）。
  三账齐套 → 单事务内复核并分配 `LT15-CERT-xxxx` 正式证码；同皮卷第二次放证返回 409。
- 禁单工序绿灯：`POST /api/certs` 或状态改为 `已签发/正式/已封` 一律拒绝，正式证码只能由放证口分配。
- 只读联查：`/api/gate/seal`、`/api/gate/appendix`、`/api/gate/inspect`、`/api/gate/archive`、
  `/api/gate/hides_board`；分席册页 `/api/{drums,neuts,dries}/ledger`、`/api/neuts/appendix`。
- 复现夹具：`tests/test_lt15_trihole_a.py`、`tests/test_lt15_ledgerlie_b.py`、`tests/test_lt15_issuepair.py`
  （须先各见红，再改生产；命令 `PYTHONPATH=backend python -m pytest tests/test_lt15_*.py -q`）。

```powershell
cd claude-workspace/scripts
python _smoke_lab_access.py --dir ..\cc-leathertan-lab --keep-up
```
