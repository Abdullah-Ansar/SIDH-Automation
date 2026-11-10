# SIDH Automation

**A Python-based desktop automation tool for assisting with marks entry on the Skill India Digital (SIDH) portal.**

SIDH Automation helps assessors reduce repetitive manual work by reading candidate assessment marks from Excel and entering them into the corresponding fields on the currently active candidate page.

The application uses Python, Playwright, Excel processing and a Tkinter desktop interface.

## Features

- **Excel Integration:** Reads candidate marks directly from Excel workbooks.
- **Automatic Excel Structure Detection:** Detects NOS units, assessment types and maximum marks dynamically.
- **Active Tab Detection:** Connects to Chrome and identifies the candidate marks section on the active browser tab.
- **Candidate Matching:** Matches the candidate displayed in the portal with the corresponding Excel record.
- **Automated Marks Entry:** Enters Theory, Practical, Viva and applicable assessment marks.
- **Absent Candidate Handling:** Skips candidates whose Excel records contain no marks.
- **Validation:** Supports checks for marks and field values before entry.
- **Multiple Job Roles:** Designed to handle different NOS structures and assessment configurations.
- **Desktop Interface:** Provides a graphical interface built with Tkinter.
- **Windows Executable:** Can be packaged as a standalone Windows application using PyInstaller.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Core programming language |
| Playwright | Browser automation |
| openpyxl | Excel workbook processing |
| Tkinter | Desktop GUI |
| PyInstaller | Windows EXE packaging |
| Google Chrome | Browser interaction |

## Project Structure

```text
SIDH-Automation/
│
├── browser/
│   ├── __init__.py
│   └── browser_connection.py
│
├── excel/
│   ├── __init__.py
│   ├── excel_reader.py
│   └── structure_detector.py
│
├── gui/
│   ├── __init__.py
│   └── app.py
│
├── portal/
│   ├── __init__.py
│   ├── marks_entry.py
│   └── page_inspector.py
│
├── verification/
│   ├── __init__.py
│   ├── candidate_matcher.py
│   ├── field_validator.py
│   └── test_validator.py
│
├── main.py
├── requirements.txt
├── build.bat
├── app.ico
└── .gitignore
```

## Requirements

- Windows 10 or Windows 11
- Python 3.12 (for running from source)
- Google Chrome
- Git (optional, for cloning the repository)

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/Abdullah-Ansar/SIDH-Automation.git
```

### 2. Open the project directory

```bash
cd SIDH-Automation
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the environment

PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the application

```bash
python main.py
```

## How It Works

1. Open SIDH Automation.
2. Select the assessment Excel workbook.
3. Allow the application to detect the Excel structure and candidate records.
4. Log in to the SIDH portal manually.
5. Open the required candidate's marks-entry page in Chrome.
6. Let the application identify the active candidate page and match the candidate against the Excel data.
7. Review the automatically entered marks.
8. Save or submit the candidate's marks manually through the portal.
9. Open the next candidate's page and repeat the process.

## Important Workflow Rules

- The assessor remains responsible for reviewing all entered marks.
- The application does not automatically log in to the portal.
- Candidate navigation and final submission remain manual.
- Candidates with `NO_MARKS` records are skipped.
- Incomplete or uncertain records should be reviewed manually.
- The application must not be used to bypass portal security or assessment rules.

## Building the Windows Executable

Install PyInstaller:

```bash
pip install pyinstaller
```

Build the executable:

```bash
python -m PyInstaller --noconfirm --clean --onefile --windowed --name SIDH-Automation --icon=app.ico --collect-all playwright --collect-all greenlet --collect-all pyee --hidden-import=excel.excel_reader --hidden-import=excel.structure_detector main.py
```

The generated executable will be available at:

```text
dist/SIDH-Automation.exe
```

## Security and Data Privacy

- Do not commit assessment workbooks containing candidate information.
- Never publish portal credentials, cookies, access tokens or browser profiles.
- Keep assessment data on authorized systems.
- Follow the applicable SIDH portal policies and organizational authorization requirements.

## Application Screenshot

<img width="1917" height="1020" alt="image" src="https://github.com/user-attachments/assets/2e6cf345-7c7d-4bd0-8233-fb4ae9702ad2" />


<img width="1916" height="1016" alt="image" src="https://github.com/user-attachments/assets/07b6ecd8-f09b-4222-a3af-5c06e8bc8a2e" />

<img width="1917" height="1021" alt="image" src="https://github.com/user-attachments/assets/b516a4e3-386f-457c-9938-f03ba1afc371" />

![Uploading image.png…]()



## Future Improvements

- Improved Excel validation and reporting.
- Enhanced browser connection diagnostics.
- Better handling of different assessment configurations.
- More detailed application logs with personal data redaction.
- Automated test coverage.
- Improved Windows installer and application distribution.

## Author

**Abdullah Ansari**

GitHub: [@Abdullah-Ansar](https://github.com/Abdullah-Ansar)

## Disclaimer

This project is intended to assist authorized assessment personnel with repetitive marks-entry tasks. It is not affiliated with or officially endorsed by Skill India Digital or any government organization. Users are responsible for ensuring that their use complies with applicable portal policies and organizational rules.
