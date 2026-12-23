# Use S3 and Oracle from VS Code

Open the entire RetailX-Team folder. All five members can run the starter tests locally. M1 runs the combined connection check. Only people implementing an integration need access to the corresponding service.

```text
Private S3 raw key -> Python in VS Code -> Oracle RAW -> PL/SQL -> warehouse
                                                ^
Oracle SQL Developer worksheet in VS Code ------+
```

The S3 bucket holds files. The Python process downloads a selected object and, in the planned loader, will bind its fields into Oracle. Oracle must already be running and reachable from the integration computer. The worksheet and Python client both need their own database connection settings.

## 1. Prepare one test input

M5 uploads tests/sample/sales_2026-10-15.csv to a private test key such as pilot/sales_2026-10-15.csv. Share the bucket name, region and full key with M1. Use a team-approved AWS profile with permission to read that object. Sign in locally with your own AWS identity. For an existing named profile, set AWS_PROFILE in the terminal before running the Python script there. An already open VS Code task may have a different environment.

## 2. Check the database separately

M2 provides the Oracle host, port, service name and schema access through approved channels. Each user keeps their password local. In Oracle SQL Developer for VS Code, add a connection with these values. Open a SQL worksheet on that connection and run:

```sql
SELECT 1 FROM dual;
```

Expect one row with 1. A browser-only Oracle FreeSQL session does not establish external client access. Verify the endpoint first. If unavailable, use an approved reachable Oracle instance or arrange a supported manual import. The default Python check uses a standard DSN and password. Wallet-only deployments require separate client configuration. A localhost address works only on the machine hosting the database.

## 3. Set up Python once on the integration computer

Install the recommended VS Code extensions. In the repository terminal on macOS or Linux run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r python/ingestion/requirements.txt
```

On Windows PowerShell use:

```powershell
py -3 -m venv .venv
.venv\\Scripts\\python.exe -m pip install -r python/ingestion/requirements.txt
```

Select the .venv interpreter in VS Code. Run **Terminal > Run Task > RetailX - Check S3 and Oracle**. Alternatively run `python python/ingestion/check_connections.py` from the activated environment. Enter the bucket name without s3://, the full object key, Oracle DSN in host:port/service_name format, username and password. Do not paste secrets into Git or chat.

The check reads one byte without printing the content and executes one SELECT. Expect S3 PASS and Oracle PASS. This verifies connectivity only. It does not upload files, load tables or test write permissions.

- **S3 failure** — Check the profile, region, key spelling, object read grant and any encryption key permission. Use a nonempty file.
- **Oracle failure** — Verify the service name, access from the integration computer, account and database client configuration with M2.
- **ModuleNotFoundError** — Check the selected interpreter and install the requirements in that environment.

## 4. Integrate the pilot

Use the [local runner](phase3.md) for Phase 3. Implement the S3 reader for Phase 4. M3 uses Glue for JSONL. M4 runs warehouse SQL against accepted rows. M5 automates the cloud steps. Use [the pilot expectations](../tests/README.md) before the real batch. The Glue-to-Oracle JDBC route is optional and is independent of the Python connection test.
