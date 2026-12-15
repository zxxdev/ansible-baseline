# A test machine: an official distribution image plus what a server has and the image lacks:
# Python for Ansible, sudo for `become`, and systemd as process 1, so the roles manage services
# as on a real host.
# The base image is pinned by digest in inventory/hosts.yml; see docs/adr/0003.
ARG BASE_IMAGE
FROM ${BASE_IMAGE}

# Tells systemd it runs in a container, so it skips what only a real machine has.
ENV container=docker

# The sudo each distribution's servers come with: sudo-rs, the Rust rewrite, on Ubuntu 26.04, and
# sudo elsewhere. The users role checks its files with that sudo's own visudo.
RUN . /etc/os-release \
    && if [ "$ID" = ubuntu ]; then sudo_package=sudo-rs; else sudo_package=sudo; fi \
    && if command -v apt-get > /dev/null; then \
      apt-get update \
      && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        python3 "$sudo_package" systemd systemd-sysv \
      && rm -rf /var/lib/apt/lists/*; \
    else \
      dnf --assumeyes --setopt=install_weak_deps=False install python3 sudo systemd \
      && dnf clean all; \
    fi

# Units that wait for hardware or a console the container does not have, and tmp.mount, which
# cannot mount /tmp without the privileges the container is not given.
RUN systemctl mask \
      systemd-firstboot.service systemd-udevd.service systemd-udevd-control.socket \
      systemd-udevd-kernel.socket getty.target console-getty.service tmp.mount

# systemd stops cleanly on this signal, not on the SIGTERM docker sends by default.
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
