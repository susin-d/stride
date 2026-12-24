# Creates the passwords of Postgres and Redis in .env, which docker compose reads. Existing ones stay.
$ErrorActionPreference = "Stop"

$envFile = Join-Path (Split-Path $PSScriptRoot -Parent) ".env"
$content = if (Test-Path $envFile) { [IO.File]::ReadAllText($envFile) } else { "" }

foreach ($name in "POSTGRES_PASSWORD", "REDIS_PASSWORD") {
    if ($content -notmatch "(?m)^$name=.+") {
        $bytes = New-Object byte[] 32
        $random = [Security.Cryptography.RandomNumberGenerator]::Create()
        $random.GetBytes($bytes)
        $random.Dispose()
        # Hexadecimal, because the passwords also become part of a URL
        $password = -join ($bytes | ForEach-Object { $_.ToString("x2") })
        if ($content -and -not $content.EndsWith("`n")) { $content += "`n" }
        $content += "$name=$password`n"
        Write-Host "Created $name in .env"
    }
}

[IO.File]::WriteAllText($envFile, $content)
