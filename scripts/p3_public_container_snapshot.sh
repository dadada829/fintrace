#!/bin/bash
# 仅公开容器白名单元数据；不接受参数，不输出 Env、凭证或私有容器。
set -eu
if [ "$#" -ne 0 ]; then
    exit 1
fi
exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/docker inspect --format '{"schema_version":"p3-public-container-evidence-v1","host":"192.168.100.128","target_port":15432,"container_id":{{json .Id}},"container_name":{{json .Name}},"image_id":{{json .Image}},"port_bindings":{{json .HostConfig.PortBindings}},"mounts":[{{range $i,$m := .Mounts}}{{if $i}},{{end}}{"Type":{{json $m.Type}},"Source":{{json $m.Source}},"Destination":{{json $m.Destination}},"RW":{{json $m.RW}}}{{end}}]}' fintrace-eval-postgres
