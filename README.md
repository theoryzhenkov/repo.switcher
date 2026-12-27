# switcher

A list of Zellij sessions, windows, projects and apps that floats over everything in Ghostty's quick terminal. Type to filter, press a key to act.

| Key | Action |
|---|---|
| `enter` | Go to the session or window, or open the project or app |
| `option+1` to `option+9`, `option+0` | Go to that result; `0` is the tenth |
| `ctrl+o` | Bring the window to the current workspace |
| `ctrl+x` | Close the window; a Zellij session keeps running |
| `ctrl+n` | Start a session with the typed name |
| `esc` | Hide |
| `ctrl+c` | Quit; the next opening starts a new one |

The query takes fzf's syntax: `'exact`, `^start`, `end$`, `!not`.

Names that start with the query come first, then looser matches.

`~/.config/ghostty/switcher-favorites` holds favourites and aliases. A star makes a favourite, which leads the list in yellow. Aliases are other names to find something by, and need no star. Changes apply the next time the switcher opens. A name covers every row that has it; put `session`, `window`, `project` or `app` before it to mean only that one.

```
# name = aliases, separated by commas
Telegram = messenger, chat
* Zen
* TIDAL = music
* app Ghostty
```

Projects are folders named `prj.*` in `~/local`, or one folder down.

## How it fits together

Ghostty shows and hides the window, and `config/ghostty/start.sh` in `repo.atlas` starts this program in it. The program keeps running while hidden, so it opens at once. It reads the list again whenever the window appears.

- `rows`, `matching`, `plan` and `picker` decide everything and touch nothing, so the unit tests cover them.
- `system` and `aerospace` read from the machine and act on it. AeroSpace's socket protocol isn't public, so the `aerospace` command runs whenever the socket gives no usable answer.
- `main` is the loop between them and the terminal.

## Work on it

```sh
nix develop
just check
just test   # unit tests, then the built program in a hidden terminal with stand-ins
```

Blood is before 1.0 and breaks compatibility between releases. `package.blood` and `flake.nix` pin the compiler, and both move together.
