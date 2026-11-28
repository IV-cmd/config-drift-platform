FROM mirror.gcr.io/library/debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-server python3 python3-apt \
    && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
    && useradd --create-home collector \
    && passwd -d collector \
    && install -o collector -g collector -m 0600 /dev/null /home/collector/demo-log-level.conf \
    && printf '%s\n' info > /home/collector/demo-log-level.conf \
    && mkdir -p /run/sshd

CMD ["sh", "-ec", "ssh-keygen -A && exec /usr/sbin/sshd -D -e -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o PermitRootLogin=no -o AllowUsers=collector"]
