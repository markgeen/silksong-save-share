FROM python:3.12-alpine

# android-tools: adb to the nx2android phone (root save dir)
# openssh-client: ssh/scp to the PC (use a relay port if the host hijacks :22)
# pycryptodome: installed with pip because the Alpine package targets another
#               interpreter in this base image
RUN apk add --no-cache android-tools openssh-client \
 && pip install --no-cache-dir --root-user-action=ignore pycryptodome

ENV PYTHONUNBUFFERED=1 TZ=Asia/Shanghai
WORKDIR /srv

COPY app /srv/app
COPY entrypoint.sh /srv/entrypoint.sh
RUN chmod +x /srv/entrypoint.sh

ENV PANEL_PORT=8093
EXPOSE 8093

ENTRYPOINT ["/srv/entrypoint.sh"]
