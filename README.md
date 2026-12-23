# Asset Vault

Asset Vault is a local-first Windows desktop catalogue for discovering and organising game development assets.

## Features

- Scans D:, E: and F: for supported assets, with exclusions for common system, cache and installed-game folders.
- Catalogues 3D models, textures, Unreal and Unity files, animations, audio and video.
- Creates cached model thumbnails and previews selected image, audio and video formats.
- Provides search, category filters, sorting, favourites, tags, notes and duplicate reporting.
- Keeps its catalogue and preview cache in `%LOCALAPPDATA%\AssetVault`.
- Lets you choose a folder on D:, E: or F: for audio and video discovery.

## Screenshots

Screenshots are not included in this source snapshot. Add an application screenshot here when one is available. The UI includes optional background music.

## Requirements

- Windows 10 or 11
- Python 3.12 recommended, available as `py -3`
- Network access on first launch so the launcher can install dependencies

## Installation

Download or clone this repository, then run `Launch.bat`. The launcher creates a local `.venv`, installs Pillow, NumPy, trimesh, pygame and FFpyPlayer when missing, and starts the application.

To start it later, run `Launch.bat` again. No standalone executable is included.

## Usage

1. Run `Launch.bat` and allow the initial scan to finish.
2. Search or filter the catalogue, then select an item to inspect it.
3. Save favourites, tags and notes in the inspector.
4. Choose a media folder in the app if you want audio or video files catalogued.

The app scans D:, E: and F: only. It does not scan C:. Asset Vault opens original files for inspection but stores its catalogue and generated thumbnails separately in `%LOCALAPPDATA%\AssetVault`.

## Dependencies and asset licensing

The launcher currently installs these unpinned packages: Pillow, NumPy, trimesh, pygame and FFpyPlayer. Their licenses include permissive licenses (MIT/BSD-style), LGPL and other third-party terms; check the installed package metadata and upstream license files before redistributing bundled dependencies. FFpyPlayer's Windows wheel may bundle FFmpeg components under GPL terms. This repository does not bundle a Python environment.

`UIAssets/gameboy_shell.png` is described in the development notes as generated casing artwork. `UIAssets/vault_background.mp3` supplies the optional background music. Its 59.7 MB file is included because the app references it, but its provenance and redistribution rights have not been independently documented. Confirm ownership or permission before public release.

## License

MIT License is applied to the project source. Third-party packages and bundled assets retain their own licensing terms.
