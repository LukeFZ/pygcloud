from rich.progress import (
    DownloadColumn,
    BarColumn,
    Progress,
    TimeRemainingColumn,
    TransferSpeedColumn,
    TextColumn,
)


def create_downloader_progress():
    return Progress(
        TextColumn("-----> "),
        TextColumn("[bold blue]{task.fields[filename]}", justify="center"),
        BarColumn(bar_width=None),
        "[progress.percentage]{task.percentage:>3.1f}%",
        "•",
        DownloadColumn(),
        "•",
        TransferSpeedColumn(),
        "•",
        TimeRemainingColumn(),
    )
