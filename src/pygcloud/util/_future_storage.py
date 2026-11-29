from anyio import Future


class FutureStorage[TKey, TResult]:
    _storage: dict[TKey, Future[TResult]]

    def __init__(self) -> None:
        self._storage = {}

    def create(self, key: TKey):
        future = Future[TResult]()
        self._storage[key] = future

    async def wait_for(self, key: TKey, remove: bool = True) -> TResult:
        future = Future[TResult]()
        self._storage[key] = future

        value = await future
        if remove:
            del self._storage[key]

        return value

    def signal(self, key: TKey, result: TResult):
        self._storage[key].return_value = result
