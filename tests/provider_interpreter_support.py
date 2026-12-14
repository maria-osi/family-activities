import json


class FakeResponse:
    def __init__(
        self, status: int, body: bytes, headers: dict[str, str] | None = None
    ) -> None:
        self.status = status
        self.body = body
        self.headers = headers or {}
        self.limits: list[int | None] = []

    def read(self, amt: int | None = None) -> bytes:
        self.limits.append(amt)
        return self.body if amt is None else self.body[:amt]

    def getheader(self, name: str, default: str | None = None) -> str | None:
        return self.headers.get(name.lower(), default)


class FakeConnection:
    def __init__(
        self,
        outcome: tuple[int, bytes] | BaseException,
        close_error: BaseException | None = None,
    ) -> None:
        self.outcome = outcome
        self.close_error = close_error
        self.requests: list[tuple[str, str, bytes, dict[str, str]]] = []
        self.response: FakeResponse | None = None
        self.closed = False

    def request(
        self, method: str, url: str, body: bytes, headers: dict[str, str]
    ) -> None:
        self.requests.append((method, url, body, headers))
        if isinstance(self.outcome, BaseException):
            raise self.outcome

    def getresponse(self) -> FakeResponse:
        status, body, *rest = self.outcome  # type: ignore[misc]
        self.response = FakeResponse(status, body, rest[0] if rest else None)
        return self.response

    def close(self) -> None:
        if self.close_error is not None:
            raise self.close_error
        self.closed = True


class Network:
    def __init__(
        self,
        *outcomes: tuple[int, bytes] | BaseException,
        close_error: BaseException | None = None,
    ) -> None:
        self.outcomes = list(outcomes)
        self.close_error = close_error
        self.connections: list[FakeConnection] = []

    def __call__(self) -> FakeConnection:
        connection = FakeConnection(self.outcomes.pop(0), self.close_error)
        self.connections.append(connection)
        return connection

    @property
    def request(self) -> tuple[str, str, bytes, dict[str, str]]:
        return self.connections[0].requests[0]

    @property
    def body(self) -> dict:
        return json.loads(self.request[2])
