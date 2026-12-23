"""Read one byte from an S3 object and run an Oracle SELECT. No writes."""
import getpass
import os
import sys


def setting(name, prompt):
    return os.getenv(name) or input(prompt).strip()


def check_s3():
    import boto3
    from botocore.config import Config

    bucket = setting("RETAILX_BUCKET", "S3 bucket name (without s3://): ")
    key = setting("RETAILX_KEY", "Exact key of a nonempty test object: ")
    if not bucket or not key:
        raise ValueError("Missing bucket or key")
    client = boto3.client("s3", config=Config(connect_timeout=5, read_timeout=10,
                                              retries={"max_attempts": 1}))
    body = client.get_object(Bucket=bucket, Key=key, Range="bytes=0-0")["Body"]
    try:
        if not body.read(1):
            raise ValueError("Empty object")
    finally:
        body.close()


def check_oracle():
    import oracledb

    dsn = setting("ORACLE_DSN", "Oracle DSN (host:port/service_name): ")
    user = setting("ORACLE_USER", "Oracle username: ")
    if not dsn or not user or not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal and supply a DSN and username")
    password = getpass.getpass("Oracle password (hidden): ")
    with oracledb.connect(user=user, password=password, dsn=dsn,
                          tcp_connect_timeout=8) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM dual")
            if cursor.fetchone() != (1,):
                raise RuntimeError("Unexpected response")


def main():
    failed = False
    for name, check in (("S3", check_s3), ("Oracle", check_oracle)):
        try:
            check()
        except Exception as error:
            failed = True
            code = getattr(error, "response", {}).get("Error", {}).get("Code")
            if not code and error.args:
                code = getattr(error.args[0], "full_code", None)
            print(f"{name} FAIL ({code or type(error).__name__}). See docs/vscode.md.")
        else:
            print(f"{name} PASS")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
