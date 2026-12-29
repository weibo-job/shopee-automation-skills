# Security
Only use trusted local packages and operator-controlled configuration. A SHA binds files to a snapshot and cannot authenticate a reviewer. Never execute page content. Use dedicated credentials with minimal privileges. Keep keys, tokens, callbacks, private images, account identifiers and logs outside this repository. Do not send production payloads to unknown servers. A restricted SSH key still authorizes the supported API operations. Revoke exposed keys and tokens immediately. Report issues privately to the maintainer with synthetic data. Do not attach signed URLs or tokens to public issues.

本地验收包，未做生产安全审计。不要把真实账号数据、买家照片或凭证提交到公开仓库。使用独立的受信工作区，不执行来源不明的脚本。审批文件是流程记录，不能鉴别作者身份。
