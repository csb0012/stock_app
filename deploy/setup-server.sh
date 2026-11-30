#!/usr/bin/env bash
# 클라우드 서버(Ubuntu 22.04/24.04) 처음 설치 — 저장소 폴더에서:  bash deploy/setup-server.sh
# 하는 일: Docker 설치 → (메모리 작으면) 스왑 → 방화벽 80/443 열기 → 보안(자동 보안 업데이트·비밀 파일 권한·SSH 점검)
#          → 도메인·비밀번호 설정 → 앱 실행
set -euo pipefail
cd "$(dirname "$0")/.."
COMPOSE="sudo docker compose -f docker-compose.cloud.yml"

echo "== 1/6 Docker 설치 확인"
if ! command -v docker >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y docker.io docker-compose-v2
  sudo systemctl enable --now docker
fi
sudo docker compose version >/dev/null || { echo "docker compose 가 없습니다: sudo apt-get install -y docker-compose-v2"; exit 1; }

echo "== 2/6 메모리 확인 (2GB 미만이면 스왑 2GB 추가)"
mem_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$mem_mb" -lt 2000 ] && ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "== 3/6 서버 안 방화벽에서 80/443 열기 (Oracle Ubuntu 이미지는 기본으로 막혀 있음)"
if sudo iptables -S INPUT 2>/dev/null | grep -q -- "-j REJECT"; then
  sudo iptables -C INPUT -p tcp -m multiport --dports 80,443 -j ACCEPT 2>/dev/null \
    || sudo iptables -I INPUT 1 -p tcp -m multiport --dports 80,443 -j ACCEPT
  sudo iptables -C INPUT -p udp --dport 443 -j ACCEPT 2>/dev/null \
    || sudo iptables -I INPUT 1 -p udp --dport 443 -j ACCEPT
  if command -v netfilter-persistent >/dev/null 2>&1; then sudo netfilter-persistent save; fi
fi

echo "== 3-1/6 보안: 자동 보안 업데이트 · SSH 점검"
# 우분투 보안 패치를 매일 자동 설치 (재부팅이 필요한 커널 패치는 설치만 하고 재부팅은 안 함)
if ! dpkg -s unattended-upgrades >/dev/null 2>&1; then
  sudo apt-get install -y unattended-upgrades
fi
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' | sudo tee /etc/apt/apt.conf.d/20auto-upgrades >/dev/null
# SSH 는 키로만 들어와야 함 (비밀번호 로그인이 켜져 있으면 인터넷에서 대입 공격을 받음) — Oracle 기본은 꺼짐
if sudo sshd -T 2>/dev/null | grep -qi '^passwordauthentication yes'; then
  echo "경고: SSH 비밀번호 로그인이 켜져 있습니다. 끄는 방법 (키로 접속되는 것 확인 후):"
  echo "  echo 'PasswordAuthentication no' | sudo tee /etc/ssh/sshd_config.d/99-no-password.conf && sudo systemctl restart ssh"
fi

echo "== 4/6 KIS 키 파일 확인"
if [ ! -f backend/.env ]; then
  echo "backend/.env 가 없습니다. PC 의 C:\\claude\\stock_app\\backend\\.env 를 이 서버의 $(pwd)/backend/.env 로 복사한 뒤 다시 실행하세요."
  echo "(복사 방법: docs/setup-cloud.md 의 '파일 옮기기')"
  exit 1
fi
# KIS 키·로그인 서명 키·DB 는 이 계정만 읽게 (같은 서버의 다른 계정·프로그램이 못 읽음)
chmod 600 backend/.env
for f in backend/.secret_key backend/stock_app.db backend/.kis_token.json backend/.kis_mock_token.json backend/.kis_ws_key.json; do [ -f "$f" ] && chmod 600 "$f"; done
if grep -qiE '^(INVITE_ONLY|REQUIRE_TOTP) *= *false' backend/.env; then
  echo "경고: backend/.env 에 INVITE_ONLY=false 또는 REQUIRE_TOTP=false 가 있습니다 — 인터넷에 여는 서버에서는 지우세요"
  echo "      (기본값 = 초대 코드로만 가입 + 2단계 인증 필수)"
fi
mkdir -p backend/app/data

echo "== 5/6 도메인·접속 비밀번호"
if [ ! -f deploy/.env ]; then
  read -rp "도메인 (예: mystock.duckdns.org): " domain
  echo "DOMAIN=$domain" > deploy/.env
fi
domain=$(grep '^DOMAIN=' deploy/.env | cut -d= -f2)
if [ ! -f deploy/auth.caddy ]; then
  echo "앱 로그인 앞에 한 번 더 묻는 접속 계정을 만듭니다 (브라우저가 처음 접속할 때 물어봄)"
  read -rp "  접속 아이디: " bu
  while true; do   # 인터넷에서 누구나 대입해 볼 수 있는 첫 관문이라 짧은 비밀번호는 받지 않음
    read -rsp "  접속 비밀번호 (12자 이상): " bp; echo
    if [ "${#bp}" -lt 12 ]; then echo "  12자 이상으로 정하세요 (예: 단어 3~4개를 이어 붙이기)"; continue; fi
    read -rsp "  한 번 더: " bp2; echo
    [ "$bp" = "$bp2" ] && break
    echo "  두 번 입력한 값이 다릅니다"
  done
  hash=$(sudo docker run --rm caddy:2.8-alpine caddy hash-password --plaintext "$bp")
  printf 'basic_auth {\n\t%s %s\n}\n' "$bu" "$hash" > deploy/auth.caddy
  chmod 600 deploy/auth.caddy
fi
my_ip=$(curl -s -4 --max-time 5 https://ifconfig.me || true)
dns_ip=$(getent hosts "$domain" | awk '{print $1}' | head -1 || true)
if [ -n "$my_ip" ] && [ "$my_ip" != "$dns_ip" ]; then
  echo "주의: $domain 이 가리키는 IP($dns_ip)가 이 서버 IP($my_ip)와 다릅니다 — DuckDNS 에서 IP 를 $my_ip 로 맞추세요."
  echo "      (맞지 않으면 HTTPS 인증서 발급이 실패합니다. 맞춘 뒤 bash deploy/update.sh)"
fi

# 매일 새벽 4시 DB 백업 (backups/ 에 최근 14개)
if ! crontab -l 2>/dev/null | grep -q "deploy/backup.sh"; then
  (crontab -l 2>/dev/null; echo "0 4 * * * cd $(pwd) && bash deploy/backup.sh >/dev/null 2>&1") | crontab -
fi

echo "== 6/6 실행 (처음엔 이미지 빌드로 5~10분)"
$COMPOSE up -d --build
echo
echo "완료: https://$domain"
echo "로그 보기: $COMPOSE logs -f --tail 100"
sleep 20
free -m | awk '/^Mem:/ {u=($2-$7)/$2*100; printf "현재 메모리 사용률 %.0f%% (%dMB 중 %dMB) — Ampere 는 20%%를 넘으면 유휴 회수 대상이 아님\n", u, $2, $2-$7}'
