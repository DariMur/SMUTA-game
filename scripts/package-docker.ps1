$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$outputRoot = Join-Path $projectRoot 'outputs'
$stagingParent = Join-Path $outputRoot ('docker-package-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
$stagingRoot = Join-Path $stagingParent 'smuta-game'
New-Item -ItemType Directory -Path $stagingRoot -Force | Out-Null

$files = @('Dockerfile', 'compose.yaml', '.dockerignore', '.env.docker.example', '.gitignore', '.gitattributes', '.npmrc', 'package.json', 'package-lock.json', 'tsconfig.json', 'next.config.ts', 'vite.config.ts', 'drizzle.config.ts', 'components.json', 'eslint.config.mjs', 'cloudflare-env.d.ts', 'postcss.config.mjs', 'README.md')
$directories = @('app', 'components', 'db', 'docker', 'drizzle', 'hooks', 'lib', 'public', 'scripts', 'vendor', 'test', 'worker', 'docs', 'examples')
foreach ($name in $files + $directories) {
    Copy-Item -LiteralPath (Join-Path $projectRoot $name) -Destination $stagingRoot -Recurse -Force
}
New-Item -ItemType Directory -Path (Join-Path $stagingRoot '.openai') | Out-Null
Set-Content -LiteralPath (Join-Path $stagingRoot '.openai/hosting.json') -Value '{"d1":"DB","r2":null}' -Encoding utf8

$archive = Join-Path $outputRoot 'smuta-game-docker.zip'
& tar.exe -a -cf $archive -C $stagingParent 'smuta-game'
if ($LASTEXITCODE -ne 0) { throw 'Failed to create Docker source archive' }
Write-Output $archive
