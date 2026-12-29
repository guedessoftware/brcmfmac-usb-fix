#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Check the generated default entry before replacing the active GRUB menu."""
import argparse
from pathlib import Path, PurePosixPath
import re
import shlex


def verify(text, kernel, initrd, fallback):
    if not re.search(r'^\s*set default=[\"\']?0[\"\']?\s*$', text, re.M):
        raise ValueError('GRUB default is not explicitly entry 0')
    declarations = list(re.finditer(r'^\s*(menuentry|submenu)\s+', text, re.M))
    if not declarations or declarations[0][1] != 'menuentry':
        raise ValueError('First menu item is not a direct kernel entry')
    first = text[declarations[0].start():declarations[1].start() if len(declarations) > 1 else len(text)]

    def paths(section, commands, multiple=False):
        result = []
        for line in section.splitlines():
            tokens = shlex.split(line, comments=True)
            if tokens and tokens[0] in commands:
                arguments = tokens[1:] if multiple else tokens[1:2]
                result.extend(PurePosixPath(token).name for token in arguments)
        return result

    if paths(first, ('linux', 'linuxefi')) != [kernel]:
        raise ValueError('First entry does not load the requested kernel')
    if initrd not in paths(first, ('initrd', 'initrdefi'), multiple=True):
        raise ValueError('First entry lacks the matching initramfs')
    if fallback not in paths(text, ('linux', 'linuxefi')):
        raise ValueError('Alternative kernel is absent from the generated menu')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--kernel', required=True)
    parser.add_argument('--initrd', required=True)
    parser.add_argument('--fallback', required=True)
    args = parser.parse_args()
    try:
        verify(args.config.read_text(), args.kernel, args.initrd, args.fallback)
    except ValueError as error:
        parser.exit(1, f'GRUB validation failed: {error}\n')
    print(f'GRUB verificado: entrada 0 usa {args.kernel}; alternativa {args.fallback} preservada.')


if __name__ == '__main__':
    main()
