# Dockhand deployment

`cmd-cachy` installs Dockhand from this root-level deployment definition.

The default `docker+podman` mode binds the native Docker socket at `/var/run/docker.sock`. In `docker=podman` takeover mode, the installer enables the rootful Podman socket and binds `/run/podman/podman.sock` into Dockhand as its Docker-compatible local socket.

Dockhand data is kept under `/var/lib/dockhand`. Additional Docker or Podman environments can be registered from Dockhand's Environments settings without changing the host-wide `docker`/`podman` command policy.
