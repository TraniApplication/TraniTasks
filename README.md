# TraniTasks

A simple, offline desktop task manager for Windows, built with Python, Qt (PySide6) and SQLite.

> **DO NOT STORE PASSWORDS IN TRANITASKS!**

## Download
Get `TraniTasks.exe` from the [latest release](https://github.com/TraniApplication/TraniTasks/releases/latest).

## Features<img width="1110" height="743" alt="image" src="https://github.com/user-attachments/assets/bff1acc4-4ea2-4aec-b0f5-a6ae4c9a54d3" />

- **Dashboard:** pending, completed, due today and overdue counts, progress and due-soon list
- **Tasks:** title, description, priority, due date, category, search and filters
- **Categories:** create, rename and delete your own
- **Notifications:** per-task reminders with your own message, and a daily summary
- **Encryption:** task and category text is encrypted on disk
- **Languages:** English (default), Spanish and Brazilian Portuguese
- **Themes:** dark and light
- **Settings:** date format, due-soon window, start screen, delete confirmation
- **Data tools:** backup, restore and CSV export

## Images

![Uploading image.png…]()


## Requirements
Windows 10 (version 1809 or later) or Windows 11, 64-bit. The built `.exe` needs no Python
installation and no internet connection.

## Usage
Run `TraniTasks.exe`. The file is not code-signed, so Windows SmartScreen may warn you
the first time: choose **More info**, then **Run anyway**, if you trust where you got it.

Shortcuts: `Ctrl+N` new task, `Enter` edit, `Delete` remove.

## Notifications
- In a task, check **Remind me on**, pick the date and time, and optionally write your message.
- In **Settings**, turn notifications and the daily summary on or off and choose its time.
- Closing the window keeps TraniTasks next to the Windows clock. Right-click its icon and choose
  **Quit** to exit. This can be turned off in Settings.
- Nothing is sent while TraniTasks is not running; missed reminders appear when you open it again.
  It does not start automatically with Windows.
- Windows settings such as Do not disturb can hide notifications.

## Encryption
Task titles, descriptions, reminder messages and category names are encrypted with Windows DPAPI,
tied to your Windows account. Dates, priorities and status are not encrypted.

- It protects the files if they are copied elsewhere or read by another user. It does **not**
  protect against programs or people using your own Windows session.
- Backups only open with the same Windows account on the same computer. If Windows is
  reinstalled or the account is lost, the text cannot be recovered. To keep a portable copy,
  export to CSV, which is **not encrypted**.

**DO NOT STORE PASSWORDS IN TRANITASKS!**

## Important notices
- Due dates and reminders are only right if the Windows date and time are right.
- Data stays on this computer only. Back it up often.

## Where data is stored
`%APPDATA%\TraniTasks\` contains `tasks.db`, `settings.json` and `errors.log`.
Restoring a backup first saves a `before-restore-*.db` copy in the same folder.

**Upgrading from 1.x:** tasks are copied from `%APPDATA%\GerenciadorTarefas\` on first run.
The old folder is left untouched and **is not encrypted**; delete it after checking your tasks.

## Build from source
1. Install 64-bit Python 3.9 to 3.15 from python.org and check "Add python.exe to PATH".
2. Run `build.bat`. It creates a virtual environment, installs dependencies, runs the tests and
   writes `dist\TraniTasks.exe`.

Tests need Windows. Run them alone with `python -m unittest -v tests.test_app`
(after `pip install -r requirements.txt`).

## Project layout
    main.py                 entry point
    app/db.py               storage, filters, summary, backup, CSV
    app/crypto.py           Windows encryption
    app/settings.py         user preferences
    app/i18n.py             translations
    app/theme.py            dark and light themes
    app/main_window.py      window, navigation, warnings
    app/*_page.py           Tasks, Categories and Settings screens
    app/dashboard.py        Dashboard screen
    app/task_dialog.py      create and edit dialog
    app/widgets.py          shared widgets
    tests/test_app.py       data and interface tests
    TraniTasks.spec         PyInstaller configuration

## License
The source code is released under the [MIT License](LICENSE). The interface uses Qt for Python
(PySide6), available under the LGPLv3. If you distribute the `.exe`, you must meet its terms.

See [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt) for third-party notices.
