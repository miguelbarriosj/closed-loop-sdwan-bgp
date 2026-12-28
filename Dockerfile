FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
python3 \
python3-pip \
iputils-ping \
net-tools \
traceroute \
openssh-client \
tcpdump \
curl \
git \
&& rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt

RUN pip3 install --no-cache-dir --break-system-packages \
-r /tmp/requirements.txt \
ansible

RUN printf "\nHost *\n KexAlgorithms +diffie-hellman-group1-sha1,diffie-hellman-group14-sha1\n
HostKeyAlgorithms +ssh-rsa\n PubkeyAcceptedAlgorithms +ssh-rsa\n Ciphers +aes128-cbc,3des-cbc,aes192-
cbc,aes256-cbc\n StrictHostKeyChecking no\n UserKnownHostsFile /dev/null\n" >> /etc/ssh/ssh_config

WORKDIR /workspace

CMD ["bash"]
