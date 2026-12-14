FROM ubuntu:noble

ARG DEBIAN_FRONTEND=noninteractive
ARG TRANSMISSION_VERSION=4.1.5-0build1~ubuntu24.04

ADD sources /sources
ADD scripts /scripts

RUN usermod -l transmission -d /home/transmission -s /sbin/nologin ubuntu && \
    groupmod -n transmission ubuntu && \
    apt update && \
    apt install -y software-properties-common && \
    add-apt-repository -y ppa:ubuntuhandbook1/transmission && \
    add-apt-repository -y universe && \
    add-apt-repository -y multiverse && \
    apt update && \
    apt install -y \
    openssl curl ca-certificates python3 \
    transmission-cli=${TRANSMISSION_VERSION} \
    transmission-daemon=${TRANSMISSION_VERSION} \
    transmission-common=${TRANSMISSION_VERSION} \
    rar \
    unrar \
    zip \
    unzip \
    libcap2-bin \
    cron \
    jq \
    supervisor \
    wget \
    git \
    curl && \
    cp /sources/supervisord.conf /etc/supervisord.conf && \
    chmod -R +x /scripts && \
    setcap cap_net_bind_service=+ep /usr/bin/transmission-daemon && \
    echo "* * * * * bash -c '. /container.env; /scripts/transcheck >>/tmp/transcheck 2>&1'" | crontab && \
    apt remove -y git software-properties-common && \
    apt autoremove -y && \
    rm -rf /var/lib/apt/lists/*

EXPOSE 80

# select-peer-port.py reads APPBOX_PORTS, sets the peer port and execs start.sh.
CMD [ "python3", "/scripts/select-peer-port.py" ]
