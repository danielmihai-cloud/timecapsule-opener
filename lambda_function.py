"""timecapsule-dev-opener: AWS Lambda function, started once a minute by EventBridge Scheduler.

It opens every capsule whose open time has passed. The same work the web app did at the start of
every request (App\\Services\\CapsuleOpener), but now exactly once per minute and even when
nobody visits the site.

The function does not publish anything itself. EventBridge Scheduler calls it asynchronously, and
the Lambda service sends an invocation record to the SNS topic timecapsule-dev-events (a Lambda
destination for successful invocations). The record contains whatever this function returns in
"responsePayload", so the function just returns the list of capsules it opened.

Settings come from environment variables (no keys in code):
  DB_HOST, DB_PORT, DB_DATABASE, DB_USERNAME, DB_PASSWORD
"""
import logging
import os
import ssl

import pg8000.native

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_connection = None  # reused by warm invocations of the same execution environment

# One atomic statement: it returns only the rows it changed itself, so a capsule is never
# opened (and reported) twice, even if two invocations overlap. Times in the database are UTC.
OPEN_DUE_SQL = """
    UPDATE capsules c
       SET opened_at = (NOW() AT TIME ZONE 'UTC')
      FROM users u
     WHERE u.id = c.user_id
       AND c.opened_at IS NULL
       AND c.open_at <= (NOW() AT TIME ZONE 'UTC')
 RETURNING c.id, c.user_id, c.title, COALESCE(c.recipient_email, u.email)
"""


def _connect():
    # RDS accepts only encrypted connections; the certificate is not verified (traffic stays
    # inside the VPC), the same as PGSSLMODE=no-verify for Node.js.
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return pg8000.native.Connection(
        user=os.environ["DB_USERNAME"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "5432")),
        database=os.environ["DB_DATABASE"],
        ssl_context=context,
        timeout=5,
    )


def lambda_handler(event, context):
    global _connection
    try:
        if _connection is None:
            _connection = _connect()
        rows = _connection.run(OPEN_DUE_SQL)
    except Exception:
        # Drop the connection so the next invocation reconnects; the error goes to the log
        # and the invocation is counted as failed (no record is sent to the topic).
        try:
            if _connection is not None:
                _connection.close()
        except Exception:
            pass
        _connection = None
        raise

    capsules = [
        {"capsuleId": row[0], "userId": row[1], "title": row[2], "recipient": row[3]}
        for row in rows
    ]
    logger.info("opened %d capsule(s)", len(capsules))
    # "count" lets the SNS filter policy drop the empty records (one is sent every minute).
    return {"event": "capsule.opened", "version": 1, "count": len(capsules), "capsules": capsules}
