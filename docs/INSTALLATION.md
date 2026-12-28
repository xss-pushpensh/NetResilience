# Installation

## Supported environment

Linux is required for kernel TCP statistics, interface inspection and traffic-control experiments. Kali Linux, Debian and Ubuntu are the primary target environments. Python 3.10 or newer is required.

## System dependencies

On Kali/Debian/Ubuntu:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip iproute2 iputils-ping iperf3 tcpdump
```

Some optional workflows may require additional compiler or capture utilities. Install only what your intended experiment needs.

## Python installation

```bash
git clone https://github.com/xss-pushpensh/NetResilience.git
cd NetResilience
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Verify installation

```bash
python -m pip check
python -m pytest -v
netresilience --help
netresilience-research --help
```

Use sudo only for commands that require privileged network operations. Keep the Python environment owned by the normal user; do not run pip with sudo inside the virtual environment.

## Troubleshooting

- If a command is not found after installation, confirm the virtual environment is active and rerun python -m pip install -e ".[dev]".
- If iperf3 is missing, install the system package and ensure the server endpoint is reachable.
- If packet capture access is denied, check capture permissions and use an authorized capture workflow.
- If tc refuses an operation because a root qdisc already exists, do not force replacement. Use a dedicated test interface or inspect the existing qdisc configuration.
