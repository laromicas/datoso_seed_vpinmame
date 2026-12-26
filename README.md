![Datoso](https://github.com/laromicas/datoso/blob/master/bearlogo.png)

# Datoso Seed Visual PinMAME

Makes the DAT of [PinMAME](https://github.com/vpinball/pinmame) for [Datoso](https://github.com/laromicas/datoso): it
downloads the newest release (also the pre-releases), runs `pinmame -listxml`, and writes a DAT with the version and the
date of that release. The DAT goes to `Pinball/VPinMAME`.

Visual PinMAME emulates the hardware of pinball machines. It has no tables: use it with e.g. Visual Pinball X.

## Installation

Datoso requires python 3.11+.

Use pip (recommended to use a virtual environment):
If you only need this plugin you can install it directly

``` bash
pip install datoso_seed_vpinmame

```

## Usage

```bash
datoso vpinmame --fetch --process     # or -f -p
datoso vpinmame -h                    # every option
```

| Setting `[VPINMAME]` | Default | Flag |
|---|---|---|
| `System` | the build that runs here | `--system {win-x64,win-x86,linux-x64,osx-x64}` |

- While the newest release is the same, a fetch downloads nothing and does not run PinMAME: the DAT stays.
- On Windows and WSL the Windows program is used. On Linux it is `xpinmame`, which needs the X11 libraries.
- Not every release has a build for Linux; then the newest one that has it is used, with a warning.
- The DAT says which ROMs are shared (`cloneof`, `romof`, `merge`), so ROMVault can make split or merged sets.

See [Datoso](https://github.com/laromicas/datoso) for configuration and the other commands.

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.
Please make sure to update tests as appropriate.

## License

[MIT](https://choosealicense.com/licenses/mit/)
