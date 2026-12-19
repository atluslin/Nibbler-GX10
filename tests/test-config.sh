set -euo pipefail
unset HOST PORT NIBBLER_API_KEY
XDG_CONFIG_HOME=$(mktemp -d)
export XDG_CONFIG_HOME
trap 'rm -rf -- "$XDG_CONFIG_HOME"' EXIT
sample="$(python3 -c 'import secrets; print(secrets.token_hex(16))')"+'$!#'
app="${1:-pkg}/usr/bin/nibbler-gx10"
"$app" config|grep '0.0.0.0:8085'
key=$("$app" key)
[[ ${#key} == 64 ]]
[[ $(stat -c %a "$XDG_CONFIG_HOME/nibbler-gx10/server.json") == 600 ]]
for v in 0 -1 65536 abc '1 2';do if "$app" config --port "$v" 2>/dev/null;then exit 1;fi;done
if "$app" config --host 1.2.3.256 2>/dev/null; then exit 1; fi
if echo ''|"$app" config --api-key-stdin 2>/dev/null;then exit 1;fi
[[ $("$app" key) == "$key" ]]
printf '%s\n' "$sample" |"$app" config --port 19090 --api-key-stdin
[[ $("$app" key) == "$sample" ]]
[[ $(NIBBLER_API_KEY=override "$app" key) == override ]]
"$app" config --host 127.0.0.1 | grep '127.0.0.1:19090'
[[ $("$app" key) == "$sample" ]]
"$app" config --reset-key >/dev/null
[[ $("$app" key) != "$sample" ]]
echo PASS
