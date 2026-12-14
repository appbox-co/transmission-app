"""Fill the Appbox login and peer port into Transmission's settings.json.

The template in /sources/settings.json holds the placeholders TR_USER,
TR_PASS and TR_PORT. They used to be replaced with sed, which broke on
passwords containing "/" (sed failed and the RPC password stayed TR_PASS),
"&", "\\" or '"'. The values are now set through the json module, so the
password is stored exactly as given.

An existing settings.json is left alone, except that an RPC password that is
still the TR_PASS placeholder, in plain text or as Transmission's salted
hash of it, is set to PASSWORD. Images up to 4.1.5 left it there.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

PLACEHOLDER = 'TR_PASS'


def is_placeholder(value):
    """True for TR_PASS itself or Transmission's "{sha1(TR_PASS + salt)}salt"."""
    if not isinstance(value, str):
        return False
    if value == PLACEHOLDER:
        return True
    if len(value) <= 41 or not value.startswith('{'):
        return False
    digest, salt = value[1:41], value[41:]
    return hashlib.sha1((PLACEHOLDER + salt).encode()).hexdigest() == digest.lower()


def keys(config, kebab):
    """The spellings of a setting present in the file, or the kebab-case one."""
    snake = kebab.replace('-', '_')
    return [key for key in (kebab, snake) if key in config] or [kebab]


def required(value, name):
    if not value:
        raise ValueError(name + ' is not set')
    return value


def fill(path, username, password, port):
    """Replace the placeholders in path; return whether the file changed."""
    text = path.read_text()
    changed = 'TR_PORT' in text
    if changed and not port.isdecimal():
        raise ValueError('LISTENING_PORT is not a port number')
    config = json.loads(text.replace('TR_PORT', port) if changed else text)
    for key in keys(config, 'rpc-username'):
        if config.get(key) == 'TR_USER':
            config[key] = required(username, 'USERNAME')
            changed = True
    for key in keys(config, 'rpc-password'):
        if is_placeholder(config.get(key)):
            config[key] = required(password, 'PASSWORD')
            changed = True
    if not changed:
        return False
    previous = path.stat()
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, prefix='.appbox-settings-', delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(config, handle, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
            os.chmod(temporary, stat.S_IMODE(previous.st_mode))
            os.chown(temporary, previous.st_uid, previous.st_gid)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    return True


def main():
    if len(sys.argv) != 2:
        raise SystemExit('Usage: fill-settings.py SETTINGS_JSON')
    try:
        fill(Path(sys.argv[1]), os.environ.get('USERNAME', ''),
             os.environ.get('PASSWORD', ''), os.environ.get('LISTENING_PORT', ''))
    except (ValueError, OSError) as error:
        raise SystemExit('Transmission settings could not be filled: ' + str(error))


if __name__ == '__main__':
    main()
