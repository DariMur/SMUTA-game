/** Fixed buckets use the same timestamp for the bucket key and its retry delay. */
export function rateWindow(now:number,windowMs:number){const bucket=Math.floor(now/windowMs);return {bucket,retryAfter:Math.ceil(((bucket+1)*windowMs-now)/1000)};}
