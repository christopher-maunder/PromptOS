# PromptOS

An experimental Linux desktop that starts at a prompt. You type what you want in plain words, and a small language model running on the computer itself does it: finds and installs programs, opens apps, works with files, changes settings.

![Alt+Tab with window previews](docs/switcher.png)

It is built on Debian 13 and runs in a Hyper-V virtual machine on Windows. Nothing you type is sent to an AI service: the model (Qwen3.5 4B) runs on the processor, with no graphics card needed. When you install something, the program's name is sent to the software sites it searches.

> **This is a prototype.** The model is small and makes mistakes. Use it in a virtual machine, and don't keep anything important in it.

## Using it

Type a request, for example `install a drawing program and open it`, `how much disk space is left?` or `turn on dark mode`. You can type the next request while it is still working; it waits in a queue. **Esc** stops the current one.

It remembers: ask `what did I install yesterday?` or `what did we do last time?`. Past requests, what was done and the answers are kept in `~/.local/share/promptos/history.jsonl`, a private file that never leaves the computer. Delete it to forget everything.

| | |
|---|---|
| **Super** (Windows key) | Bring the prompt to the front, or put it back |
| **Ctrl+Alt+Space** | The same, for when Windows keeps the Super key for itself |
| **Alt+Tab** | Switch windows, with previews and names |
| **Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+A** | Copy, cut, paste and select all, shared with every app. Drag over the conversation to select it |
| **Bar at the bottom** | Click an app to switch to it or minimise it; middle-click closes it |

Hyper-V normally passes the Windows key to the virtual machine only in full screen.

## Installing programs

Ask for any program by name. If Debian has it, that version is used. If not, PromptOS looks further and shows a button for each way it found, so you choose:

1. **The maker's own repository**, for example Microsoft's for VS Code or Spotify's for Spotify. Only repositories on [extrepo](https://salsa.debian.org/extrepo-team/extrepo-data), the list Debian reviews and signs, can be added.
2. **Flathub**, a public Linux app store.
3. **A GitHub release or PyPI**, only when nothing above has it, and only from a well-known project with the same name.

If the way you pick fails, it offers the ones that are left.

## Building it

You need Windows with Hyper-V, Docker Desktop (running), about 20 GB of free disk space, and at least 16 GB of memory.

```powershell
git clone https://github.com/christopher-maunder/PromptOS.git
cd PromptOS
.\build.ps1 -Name PromptOS
Start-VM PromptOS
vmconnect localhost PromptOS
```

The script downloads the model (2.7 GB, checked by SHA-256), builds the system in Docker, makes the disks and creates the virtual machine. By default the VM's files go in `C:\Hyper-V\PromptOS`, with 10 GB of memory. See the top of [`build.ps1`](build.ps1) for the options.

## Trying it on a real computer

`build-iso.ps1 -Model <path to the model file>` makes `out\PromptOS.iso` (about 3.5 GB). Write it to a USB stick with a tool that copies it exactly (balenaEtcher, or Rufus in DD mode). **That erases the stick.** Then start the computer from it.

- It runs from the stick and does not write to the computer's own drives unless you ask for a command that does. There is no installer.
- Everything is forgotten when you restart: installed programs, files, history and Wi-Fi passwords. There is no undo.
- It needs a 64-bit Intel or AMD processor and at least 8 GB of memory. Installed programs use memory too, so 16 GB is better.
- Join Wi-Fi from the bar. The password goes to the network window, not to the AI.
- It starts with Secure Boot on or off, and on older BIOS computers. It has been tested in virtual machines only.

## How it stays safe

The model is never trusted to decide what is safe. The rules are enforced by the code around it:

- **You approve changes.** Commands, file writes and installs show exactly what will happen and wait for a yes. Opening an app, changing the volume and switching between light and dark mode do not ask.
- **Looking is sealed off.** Commands that only read run in a sandbox with no network and no way to write.
- **Text in files can't give orders.** Once the model has read a file or command output, anything that changes the system is blocked if your request only asked for information.
- **No download-and-run.** Commands that fetch a script and run it are refused unless you gave the address yourself.
- **Undo.** A restore point is saved before each system change; `undo the last change` goes back to it and restarts.
- **Trash.** Files the model deletes from your home folder go to the trash.

### Known limits

- When you ask for a change based on a file ("follow the steps in this file"), the approval box is the only protection against instructions hidden in it. Read it.
- The virtual machine signs in by itself, and the `user` account can make administrator changes through `ai-admin` without a password. Any program running as that user could do the same.
- A repository you add stays after its program is removed, and its maker can then deliver updates to this computer.
- Replacing a file keeps no backup.
- Hyper-V gives the virtual machine no speakers, so there is no sound there. The sound software is installed, but has only been tested with a pretend speaker.
- The clipboard is not shared with Windows.
- Secure Boot is off for the virtual machine, because its startup files are not signed.
- Undoing an app installed from Flathub has not been tested.

## What's inside

| Path | What it is |
|---|---|
| `Dockerfile` | The whole system: Debian 13 packages, the model server (llama.cpp) and the window manager (labwc, built from source for its window previews) |
| `make-disk.sh` | Turns that into a startup disk with btrfs restore points |
| `build.ps1` | Runs both and creates the virtual machine |
| `build-iso.ps1`, `iso/` | Makes the USB version, with drivers for real computers |
| `files/usr/local/lib/promptos/agent.py` | The agent: tools, safety rules, conversation |
| `files/usr/local/lib/promptos/sources.py` | Finds programs that Debian does not have |
| `files/usr/local/lib/promptos/ui.py` | The prompt. There is also something hidden in it, for people who like old films about computers |
| `files/usr/local/sbin/ai-admin` | The only door to administrator rights |
| `files/etc/xdg/labwc`, `files/etc/xdg/waybar` | Shortcuts, window switcher and bar |

## Tests

The tests give the real model real requests and check what it actually did. They answer approvals by themselves, install software and change settings, so only run them on a throwaway VM.

1. Before building, put your own public SSH key in `vmkey.pub`. Without that file, remote login is off.
2. Build a VM, start it, and find its address with `(Get-VMNetworkAdapter <name>).IPAddresses`.
3. From Git Bash: `tests/run.sh <address> <private key> traps files facts legit apps software system history repos`

Run `apps` before `repos`: once a repository has been added, its programs install without the choice that `apps` checks for.

Last full run, 31 December 2026, on two virtual machines built from this recipe and updated with the final code: all 58 requests passed. `apps` was repeated on the second machine because of the order described above. Results vary between runs, because the model does not always answer the same way. For example, when asked to rename a file to the word "Budget" it has sometimes used "budget".

## Licence

[MIT](LICENSE) for the files in this repository. The programs and the model it downloads while building have their own licences.
