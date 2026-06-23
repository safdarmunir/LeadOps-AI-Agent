import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class FakeEmailResult:
    message_id: str
    simulated: bool


class FakeEmailProvider:
    """Safe transport: records simulated messages and never performs SMTP delivery."""

    sent_messages: list[dict[str, str]] = []

    def __init__(self, simulate_failure: bool = False) -> None:
        self.simulate_failure = simulate_failure

    def send(self, *, recipient: str, subject: str, body: str, dry_run: bool) -> FakeEmailResult:
        if self.simulate_failure:
            raise RuntimeError("Fake provider failure simulation.")
        message_id = f"fake-{uuid.uuid4()}"
        self.sent_messages.append(
            {"message_id": message_id, "recipient": recipient, "subject": subject, "body": body}
        )
        return FakeEmailResult(message_id=message_id, simulated=dry_run)
