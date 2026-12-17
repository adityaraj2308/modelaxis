# Only use on a synthetic, quiescent ModelAxis lab with dedicated private storage.
param([ValidatePattern("^[a-z][a-z0-9_-]+$")][string]$Project="mxdef16")
$ErrorActionPreference="Stop"
$PSNativeCommandUseErrorActionPreference=$true
$src="$Project-database-1"
$target="mxrestore-"+[guid]::NewGuid().ToString("N").Substring(0,10)
$backup=Join-Path $env:TEMP "$target.dump"
$image=docker --context desktop-linux inspect $src --format '{{.Image}}'
$query="SELECT version_num,(SELECT count(*) FROM users),(SELECT count(*) FROM workspaces),(SELECT count(*) FROM request_logs),(SELECT count(*) FROM registry_entries),(SELECT count(*) FROM routing_artifacts),(SELECT count(*) FROM operator_events) FROM alembic_version"
$prior=$env:POSTGRES_PASSWORD
try {
  $env:POSTGRES_PASSWORD=[guid]::NewGuid().ToString("N")
  docker --context desktop-linux run --rm -d --network none --name $target --tmpfs /var/lib/postgresql/data -e POSTGRES_USER=modelaxis -e POSTGRES_DB=modelaxis -e POSTGRES_PASSWORD $image
  docker --context desktop-linux exec $src pg_dump -U modelaxis -Fc --no-acl -f /tmp/$target.dump modelaxis
  docker --context desktop-linux cp "${src}:/tmp/$target.dump" $backup
  docker --context desktop-linux exec $src unlink "/tmp/$target.dump"
  docker --context desktop-linux cp $backup "${target}:/tmp/lab.dump"
  Start-Sleep 12
  docker --context desktop-linux exec $target pg_restore --exit-on-error --no-owner --no-privileges -U modelaxis -d modelaxis /tmp/lab.dump
  $a=docker --context desktop-linux exec $src psql -At -U modelaxis -d modelaxis -c $query
  $b=docker --context desktop-linux exec $target psql -At -U modelaxis -d modelaxis -c $query
  Write-Output $a
  Write-Output $b
  if (!$a -or $a -ne $b) { throw "Restore counts differ" }
} finally {
  $env:POSTGRES_PASSWORD=$prior
  docker --context desktop-linux stop $target
  if(Test-Path -LiteralPath $backup){ Remove-Item -LiteralPath $backup }
}
