# 自建 SSH 转发
此模式不需要开放 Web 接口。使用用户自己管理的 Linux 主机、受限的专用账号和 OpenSSH。将上传器 scripts/transport.py 放在 /opt/shopee/transport.py，由管理员维护，运行账号只读。按直连说明在服务器私密目录准备凭证与令牌。示例包装程序 /opt/shopee/serve 仅管理员可改：

```sh
#!/bin/sh
set -eu
umask 077
set -a
. /etc/shopee/merchant.env
set +a
exec /usr/bin/python3 /opt/shopee/transport.py rpc
```

merchant.env 仅供该账号读取，只含管理员维护的 shell 变量，不能由客户端提供。保证 Python 3.9+，令牌文件所在目录私有。使用专用公钥，在 authorized_keys 的该钥匙行前加 restrict,command="/opt/shopee/serve"。禁止代理转发和交互 shell。这把密钥能触发商户写入，仅交给可信管理员，不能共享给公共用户。

客户端 ~/.ssh/config 配置 Host shopee-helper，指定 HostName、User、IdentityFile 和 IdentitiesOnly yes。通过可信渠道确认主机指纹，写入 known_hosts。客户端只设置 SHOPEE_MERCHANT_ID 和 SHOPEE_CONNECTION_MODE=vps。先授权执行 metadata.py get_category。断线按未知结果恢复，禁止自动重发。该部署未经真实服务器联调。
