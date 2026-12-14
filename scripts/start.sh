#!/usr/bin/env bash

declare -p | grep -Ev '^declare -[[:alpha:]]*r' > /container.env

# if [[ ${WEB_UI} == "combustion" ]]; then
#     export TRANSMISSION_WEB_HOME=/opt/transmission-ui/combustion-release
#     elif [[ ${WEB_UI} == "transmission-web-control" ]]; then
#     export TRANSMISSION_WEB_HOME=/opt/transmission-ui/transmission-web-control
#     elif [[ ${WEB_UI} == "kettu" ]]; then
#     export TRANSMISSION_WEB_HOME=/opt/transmission-ui/kettu
# else
#     export TRANSMISSION_WEB_HOME=/usr/share/transmission/web
# fi

export TRANSMISSION_WEB_HOME=/usr/share/transmission/public_html

if [ ! -f /etc/app_configured ]; then
    mkdir -p /etc/supervisor/conf.d
cat << EOF > /etc/supervisor/conf.d/transmission.conf
[program:transmission]
command=/bin/su -s /bin/bash -c "export TRANSMISSION_WEB_HOME=${TRANSMISSION_WEB_HOME} && export TERM=xterm && ulimit -n 1048576; /usr/bin/transmission-daemon --foreground --config-dir /torrents/config/transmission/" transmission
autostart=true
autorestart=true
priority=1
stdout_events_enabled=true
stderr_events_enabled=true
stdout_logfile=/dev/stdout
stdout_logfile_maxbytes=0
stderr_logfile=/dev/stderr
stderr_logfile_maxbytes=0
EOF
    
cat << EOF > /etc/supervisor/conf.d/transcheck.conf
[program:transcheck]
command=/scripts/transcheck
autostart=true
autorestart=true
priority=90
startsecs=10
startretries=9999  
stdout_events_enabled=true
stderr_events_enabled=true
stdout_logfile=/dev/stdout
stdout_logfile_maxbytes=0
stderr_logfile=/dev/stderr
stderr_logfile_maxbytes=0
EOF
fi

###########################[ TRANSMISSION SETUP ]###############################

if [ ! -f /etc/app_configured ]; then
    mkdir -p /torrents/downloading
    mkdir -p /torrents/completed
    mkdir -p /torrents/config/transmission
    mkdir -p /torrents/config/log
    mkdir -p /torrents/config/torrents
    mkdir -p /torrents/watch
    if [ -f /torrents/config/transmission/settings.json ]; then
        cp /torrents/config/transmission/settings.json /torrents/config/transmission/settings.json.backup
    fi

    [ -f /torrents/config/transmission/settings.json ] || cp /sources/settings.json /torrents/config/transmission/settings.json
    # Fails closed: a start that cannot set the login never runs Transmission.
    python3 /scripts/fill-settings.py /torrents/config/transmission/settings.json || exit 1
fi

ls -d /torrents/* | grep -v home | xargs -d "\n" chown -R transmission:transmission

###########################[ MARK INSTALLED ]###############################

# The callback is only marked pending here and sent in the background, so
# Transmission starts whatever the API answers. The old blocking loop held
# supervisord back while the API was unreachable. Transmission has
# expect_callback = 0, so Appbox confirms the install itself and this call is
# normally answered 401; that is expected.
if [ ! -f /etc/app_configured ]; then
    touch /etc/appbox_callback_pending
    touch /etc/app_configured
fi

if [ -f /etc/appbox_callback_pending ]; then
    (
        /scripts/appbox-installed-callback
        rm -f /etc/appbox_callback_pending
    ) &
fi

exec /usr/bin/supervisord -n -c /etc/supervisord.conf