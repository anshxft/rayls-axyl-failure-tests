# 4-validator QBFT Besu 26.11.3 network with local account + node permissioning (Linux or WSL2).
# The throwaway accounts are private keys 1, 2 and 3: never use them anywhere else.
# BESU = command that runs besu, LAB = data folder.
# Usage: bash net.sh init | stop <n> | start <n> | up | down
set -e
RUN=${LAB:-$HOME/w6/run}
B=${BESU:-besu}
ALLOWED='"0x7e5f4552091a69125d5dfcb7b8c2659029395bdf","0x2b5ad5c4795c026514f8317c7a215e218dccd6cf"'
init() {
  mkdir -p $RUN
  test ! -e $RUN/net || { echo "$RUN/net exists"; exit 1; }
  cp "$(dirname "$0")/genesis_config.json" $RUN/genesis_config.json
  $B operator generate-blockchain-config --config-file=$RUN/genesis_config.json --to=$RUN/net --private-key-file-name=key >/dev/null
  i=1; enodes=""
  for d in $RUN/net/keys/*; do
    mkdir -p $RUN/node$i && cp $d/key $RUN/node$i/key
    pub=$(sed 's/^0x//' $d/key.pub)
    enodes="$enodes${enodes:+,}\"enode://$pub@127.0.0.1:$((30302+i))\""; i=$((i+1))
  done
  printf 'accounts-allowlist=[%s]\nnodes-allowlist=[%s]\n' "$ALLOWED" "$enodes" > $RUN/permissions.toml
  echo "$enodes" > $RUN/enodes.txt
}
start() {
  n=$1; boot=$(cut -d, -f1 $RUN/enodes.txt | tr -d '"')
  mkdir -p $RUN/node$n; cp $RUN/permissions.toml $RUN/node$n/permissions_config.toml
  nohup $B --data-path=$RUN/node$n --genesis-file=$RUN/net/genesis.json --node-private-key-file=$RUN/node$n/key \
    --p2p-host=127.0.0.1 --p2p-port=$((30302+n)) --bootnodes=$boot \
    --rpc-http-enabled --rpc-http-host=0.0.0.0 --rpc-http-port=$((8544+n)) --rpc-http-api=ETH,NET,QBFT,WEB3,ADMIN,TXPOOL,PERM \
    --host-allowlist="*" --min-gas-price=0 --profile=ENTERPRISE \
    --permissions-accounts-config-file-enabled --permissions-accounts-config-file=$RUN/node$n/permissions_config.toml \
    --permissions-nodes-config-file-enabled --permissions-nodes-config-file=$RUN/node$n/permissions_config.toml \
    >> $RUN/node$n.log 2>&1 &
}
stop() { pkill -f "data-path=$RUN/node$1 " || true; }
case "$1" in
  init) init ;;
  start) start $2; wait ;;
  stop) stop $2 ;;
  up) for n in 1 2 3 4; do start $n; done; wait ;;
  down) for n in 1 2 3 4 5; do stop $n; done ;;
esac
