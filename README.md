# L4D2 创意工坊静态清单仓库模板

目标：不用自己维护服务器，也不用人工 Git 操作。仓库公开作为后台存储，GitHub Actions 自动验签/签名/发布；App 只认签名清单。

## 一次性设置

1. 新建一个公开仓库（例如 `l4d2-workshop-catalog`），本目录全部内容作为仓库根。
2. 在仓库 Settings → Secrets and variables → Actions 新建 secret：
   - 名称：`CATALOG_SIGNING_KEY`
   - 值：`catalog-keys/private.pem` 的完整文本（此私钥不要提交进仓库 / 不要放 APK）。
3. 确认 Actions 设置为允许运行，Workflow permissions 设为 Read and write。
4. 把 `index.json` 改成你的模组清单（字段见 `l4d2-sample/catalog-sample/index.json`，并补充 `author/tags/preview_url/source_url` 等）。
5. 可选：在 Repository variables 设置 `CATALOG_SOURCE_URL`，让 `scripts/update_catalog.py` 每次拉取外部元数据 JSON 并替换 `index.json`。不设置则保持仓库里的 index.json。
6. 手动点一次 Actions → catalog-publish → Run workflow，验证生成 `index.json.sig` 并提交。

## App 填写地址

`https://raw.githubusercontent.com/<owner>/<repo>/main/index.json`

可以填多个地址（逗号分隔），App 会按顺序回退；最近一次验签成功的清单会保存在 App 私有目录，断网/仓库故障时显示离线缓存。

## 刷新和持久化

- catalog-publish：每小时检查一次；`index.json`/脚本变化时 push 也会触发；`workflow_dispatch` 可手动触发。
- heartbeat：每月一次，同时 catalog workflow 每天写 `heartbeat.txt`，减少公开仓库 60 天无活动导致 schedule 被停用的风险。
- 如需更强心跳：用外部免费 cron 调 GitHub API 触发 `workflow_dispatch`（token 放外部定时器，不放 App）。
- VPK 大文件建议放 GitHub Releases（普通仓库/Blob 有 100MB 限制）；清单/图片放仓库即可。
- 签名私钥务必离线加密备份；丢失后无法再发更新签名，更换公钥需要发新版 App。
