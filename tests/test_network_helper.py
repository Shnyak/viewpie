[Unit]
Description=WallVision network configuration request socket

[Socket]
ListenStream=/run/wallvision-network.sock
SocketUser=root
SocketGroup=wallvision
SocketMode=0660
RemoveOnStop=yes
Service=wallvision-network.service

[Install]
WantedBy=sockets.target
