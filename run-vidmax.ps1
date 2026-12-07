$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

$Port = if ($env:VIDMAX_HTTP_PORT) { $env:VIDMAX_HTTP_PORT } else { "8000" }

Write-Host "Building and starting VidMax..."
docker compose up --build -d
if ($LASTEXITCODE -ne 0) {
    throw "Docker Compose failed. Make sure Docker Desktop is running."
}

$DefaultRoute = Get-NetRoute -DestinationPrefix "0.0.0.0/0" -ErrorAction SilentlyContinue |
    Sort-Object -Property RouteMetric |
    Select-Object -First 1

$LanIp = $null
if ($DefaultRoute) {
    $LanIp = (Get-NetIPAddress -InterfaceIndex $DefaultRoute.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
        Select-Object -First 1).IPAddress
}

if (-not $LanIp) {
    $LanIp = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object {
            $_.IPAddress -notlike "127.*" -and
            $_.IPAddress -notlike "169.254.*" -and
            $_.AddressState -eq "Preferred"
        } |
        Select-Object -First 1).IPAddress
}

Write-Host ""
Write-Host "VidMax is running."
Write-Host "On this laptop: http://localhost:${Port}"
if ($LanIp) {
    Write-Host "Same Wi-Fi:     http://${LanIp}:${Port}"
} else {
    Write-Host "Could not detect a LAN IP automatically. Run ipconfig to find it."
}
Write-Host ""
Write-Host "Stop with:      docker compose down"
Write-Host "Logs:           docker compose logs -f"
Write-Host ""

Start-Process "http://localhost:${Port}"
