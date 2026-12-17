try {
  const response = await fetch(`http://127.0.0.1:${process.env.PORT || 3000}/api/game?bootstrap=1`, {signal: AbortSignal.timeout(8000)});
  const body = await response.json();
  process.exit(response.ok && body.ready === true ? 0 : 1);
} catch {
  process.exit(1);
}
