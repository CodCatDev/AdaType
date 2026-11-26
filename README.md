# AdaType Studio

<img width="1920" height="1048" alt="ada-image" src="https://github.com/user-attachments/assets/ea7023f4-0e50-4fee-83d6-fff16786094d" />

A lightweight, modern Integrated Development Environment (IDE) for the **Ada** programming language built with **GTK4** and **Libadwaita**.

## Features

- **Code Editor**: Syntax highlighting for Ada (`.ads` / `.adb`), search, and quick Spec/Body switching.
- **LSP Integration**: Powered by `ada_language_server` (ALS) for live diagnostics, code completion, hover tooltips, and Go-to-Definition.
- **Code Outline**: Symbol tree powered by ALS with an automatic fallback parser based on `libadalang`.
- **Alire Integration**: Create new binary or library projects (`alr init`), browse the crate index, and install dependencies (`alr with`) directly from the UI.
- **Integrated Terminal**: Built-in VTE terminal for building (`alr build`), running (`alr run`), and syntax checking.

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl + O` | Open Alire project folder |
| `Ctrl + N` | New file |
| `Ctrl + S` | Save current file |
| `Ctrl + Shift + S` | Save all files |
| `Ctrl + F` | Find in file |
| `Alt + O` | Switch between `.ads` and `.adb` |
| `F12` | Go to definition |
| `Ctrl + B` | Build project (`alr build`) |
| `Ctrl + R` | Run project (`alr run`) |

## Installation (Fedora / RPM)

1. Download the latest `.noarch.rpm` package from the [Releases](https://github.com) page.
2. Install it using `dnf`:
   ```bash
   sudo dnf install ./ada-type-*.noarch.rpm
   ```
3. Launch **AdaType Studio** from your application menu or run `ada-type` in the terminal.

### Optional Tools
For full IDE functionality, ensure **Alire** (`alr`) and **Ada Language Server** (`ada_language_server`) are installed and available in your `PATH`.

## License

This project is licensed under the [Apache-2.0 License](LICENSE).
