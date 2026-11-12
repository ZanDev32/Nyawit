"""xray utilities"""

import re
import subprocess
from typing import Dict


def get_version(xray_path: str) -> str | None:
    """
    get xray version by running its executable
    :param xray_path:
    :return: xray version
    """
    cmd = [xray_path, "version"]
    output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode()
    match = re.match(r"^Xray (\d+\.\d+\.\d+)", output)
    if match:
        return match.group(1)
    return None


def get_x25519(xray_path: str, private_key: str = None) -> Dict[str, str] | None:
    """
    get x25519 public key using the private key
    :param xray_path:
    :param private_key:
    :return: x25519 publickey
    """
    cmd = [xray_path, "x25519"]
    if private_key:
        cmd.extend(["-i", private_key])
    output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode("utf-8")

    def field(*labels):
        for label in labels:
            found = re.search(
                rf"^{re.escape(label)}:\s*(\S+)", output, re.MULTILINE
            )
            if found:
                return found.group(1)
        return None

    # xray >= 25.9 prints "PrivateKey"/"Password (PublicKey)"
    private = field("Private key", "PrivateKey")
    public = field("Public key", "Password (PublicKey)")
    if private and public:
        return {"private_key": private, "public_key": public}
    return None
