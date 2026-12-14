# Contributing

Thanks for helping to grow the embinotec ESPHome IR library. This guide explains how to add remotes, which checks every pull request has to pass, and how releases are made.

## In short

1. Open an issue (or pick an existing one).
2. Create a branch named `<issue>-short-description`, e.g. `12-add-osram-remote`.
3. Make your change and add a changelog fragment `.doc/<issue>.<type>.md`.
4. Open a pull request whose description says `Closes #<issue>`.
5. Wait until all required checks are green, then merge.

## Branches and pull requests

- Branch names start with the issue number, optionally with a prefix: `12-display-fix`, `fix/12-display`, `issue-12`.
- Link the issue in the PR title or description with a closing keyword: `Closes #12`, `Fixes: #12` or `Resolves #12`.
- One PR should cover one issue. If a PR closes several issues, every one of them needs its own fragment.

## Required checks

| Check | What it enforces |
| --- | --- |
| **Changelog-Fragment check** | A non-empty towncrier fragment exists for every linked issue |
| **Validate remotes** | Folder layout, file names, images, button count and an `esphome config` test for every remote |
| **Sanitize** | No secrets or passwords in the published configuration |

The checks must be configured once by a maintainer as *required status checks* (Settings → Branches → Branch protection rule → Require status checks). Without that, a failing check does not block the merge.

## Adding a remote

Every remote lives in its own folder under `esphome/remote/`. The folder name is the manufacturer, written in capital letters:

```
esphome/remote/
  OSRAM/
    OSRAM-LIGHT-24btn.yaml
    OSRAM-LIGHT-24btn.webp
  CANDLE/
    CANDLE-FlyingCandle-3btn.yaml
    CANDLE-FlyingCandle-3btn.webp
```

### File name

```
<MANUFACTURER>-<remote>-<buttons>btn.yaml
```

- `<MANUFACTURER>`: capital letters and digits, identical to the folder name.
- `<remote>`: letters, digits and underscores, no hyphen.
- `<buttons>`: the number of buttons in the file. The check fails if the number does not match.
- Extension is `.yaml`, not `.yml`. Only one folder level below `esphome/remote/` is allowed.

### Image

- Same name as the YAML, extension `.webp` (for example `OSRAM-LIGHT-24btn.webp`).
- Format WebP, **600 x 800 pixels** (width x height).
- Show the remote from the front on a plain background. A WebP without a matching YAML file is rejected as well.

### YAML content

The file contains one top-level `button:` list. Every entry has `platform`, `id`, `name`, `device_id`, `web_server` (with `sorting_group_id`) and `on_press`:

```yaml
## OSRAM LIGHTBULB remote, 24 buttons

button:
  - platform: template
    id: osram_lightbulb_24btn_on
    name: "${ir_prefix} on"
    device_id: osram_lightbulb_24btn
    web_server:
      sorting_group_id: osram_lightbulb_24btn_sorting
      sorting_weight: 1
    on_press:
      - remote_transmitter.transmit_pioneer: {rc_code_1: 0x0007, rc_code_2: 0x0000}
  - platform: template
    id: osram_lightbulb_24btn_off
    name: "${ir_prefix} off"
    device_id: osram_lightbulb_24btn
    web_server:
      sorting_group_id: osram_lightbulb_24btn_sorting
      sorting_weight: 2
    on_press:
      - remote_transmitter.transmit_pioneer: {rc_code_1: 0x0006, rc_code_2: 0x0000}
```

Rules:

- Start every button name with `${ir_prefix}`. The including configuration sets the prefix.
- Every button has an `id`, a `device_id` and a `web_server: sorting_group_id`. One remote file is one sub-device with one sorting group.
- IDs contain **only lowercase letters, digits and underscores**, start with a letter, and never contain hyphens. `duni-on` is rejected, use `duni_on`.
- IDs must be unique across the whole library: every `id` once, and a `device_id` or `sorting_group_id` only in the file it belongs to. Otherwise two packages in one configuration collide.
- Recommended naming (the check only warns): `device_id` is the file name in lowercase with `-` replaced by `_` (`OSRAM-LIGHTBULB-24btn.yaml` gives `osram_lightbulb_24btn`) and `sorting_group_id` is `<device_id>_sorting`. Prefix every button `id` with the `device_id`.
- Write the action parameters in **flow style** on one line (`{key: value, ...}`). It cannot lose its indentation when copied.
- Button names must be unique within a file. ESPHome rejects duplicates.
- Every button gets its own code. The check warns if two buttons send the same code.
- Use two spaces for indentation and never tabs. Do not copy from a web page without checking for non-breaking spaces.
- No `!secret` and no credentials.
- The including configuration declares the sub-devices (`esphome: devices:` with `relation`) and the sorting groups (`web_server: sorting_groups:`) for these IDs. The CI test configuration does that automatically.

### Recording the codes

Flash the IR booster firmware and open its web interface. Point the remote at the receiver and press a key. The text sensor **Dekodiert (YAML)** shows the code if the protocol is known, otherwise **Raw (YAML)** does. Turn the block into one line in flow style and paste it into the button. Test every button on the real device before you open the PR.

### Checking locally

```bash
pip install pyyaml pillow esphome
python tools/validate_remotes.py esphome/remote
```

The CI additionally runs `esphome config` for each remote, wrapped in a minimal ESP32-C3 configuration with a `remote_transmitter` and `ir_prefix: "TEST"`.

## Changelog fragments

The changelog is generated with [towncrier](https://towncrier.readthedocs.io/). Every user-visible change needs a fragment in `.doc/`.

```
.doc/<issue>.<type>.md
.doc/<issue>.<type>.<counter>.md     # several fragments of the same type for one issue
```

Example: `.doc/12.add.md` containing

```markdown
Added the OSRAM LIGHT 24-button remote.
```

| Type | Use for |
| --- | --- |
| `add` | New remotes or features |
| `chg` | Changed behaviour or renamed buttons |
| `fixed` | Corrected codes and other fixes |
| `rm` | Removed remotes or features |
| `dep` | Deprecated items |
| `security` | Security-relevant changes |

The headings are defined in `towncrier.toml`. Write one or two sentences for the people who read the changelog, not a commit message. An empty fragment does not count.

For changes without user impact (CI only, typos in docs) a maintainer can set the label `no-changelog`. The check is then skipped.

Preview the next release notes without changing any file:

```bash
towncrier build --draft --version 0.0.0
```

**Do not edit `CHANGELOG.md` by hand below the marker `<!-- towncrier release notes start -->`.** The release job writes that section from the fragments. If the heading of a version is already in the file, `towncrier build` aborts with *"It seems you've already produced newsfiles for this version?"*.

## YAML style

- Explanations are comments with a **double hash** (`##`). Sections get a banner:

  ```yaml
  ## ------ LOGGING ------
  ## Options: NONE, ERROR, WARN, INFO, DEBUG, VERBOSE, VERY_VERBOSE
  logger:
    level: DEBUG
  ```

- Code that is only switched off keeps a **single hash** (`#`), so it is easy to tell from an explanation:

  ```yaml
  #globals:
  # - platform: gpio
  ```

- Put `substitutions:` at the top of a file, indent with two spaces, and keep lines short enough to review.
- Never commit real credentials. Wi-Fi names and passwords belong in your own `secrets.yaml`.

## Releases

Maintainers publish releases.

- Releases use semantic versioning and a tag like `v0.2.2`.
- Create **one tag per version** and do not move or re-push it. A second run for the same version finds the heading in the changelog and fails. Fix a broken release with the next patch version.
- The release workflow builds the changelog from the fragments with `towncrier build`, which also consumes them.
- The sanitizer runs on every push and on release. It replaces secrets and passwords in the main project YAML and the examples under `examples/` with placeholders in guillemets (`« »`) and commits the cleaned files to `sanitized/`. Do not edit `sanitized/` by hand.
- The published configuration must not contain `!secret` references or passwords. Users enter their own Wi-Fi settings.

## Questions

Open an issue if something in this guide is unclear or a check fails for no obvious reason.
