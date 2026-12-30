// Serves the touch-stick page to the phone, and passes its stick values to Unreal.
// Phone (WebSocket, port 8123) <-> this program <-> Unreal (UDP 127.0.0.1:8124). No packages needed.
import http from 'node:http';
import dgram from 'node:dgram';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { networkInterfaces } from 'node:os';

const PORT = 8123, GAME = 8124;
const game = dgram.createSocket('udp4');
game.on('error', () => {});                                  // Windows reports an error here when the game is not running
game.bind(0, '127.0.0.1');
let phone = null;                                            // one phone; a new one replaces the old one

const server = http.createServer((req, res) => {
  if (req.url !== '/') { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(readFileSync(new URL('./index.html', import.meta.url)));
});

server.on('upgrade', (req, socket) => {
  const key = req.headers['sec-websocket-key'];
  if (!key) { socket.destroy(); return; }
  const accept = createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
  socket.setNoDelay(true);
  socket.on('error', () => {});
  phone?.destroy();
  phone = socket;
  console.log('Phone connected:', socket.remoteAddress);
  let data = Buffer.alloc(0);
  socket.on('data', chunk => {
    data = Buffer.concat([data, chunk]);
    // ponytail: only short frames (up to 125 bytes), which is all the page sends. Anything else closes the link.
    while (data.length >= 6) {
      const size = data[1] & 127, type = data[0] & 15;
      if (!(data[1] & 128) || size > 125 || type === 8) { socket.destroy(); return; }
      if (data.length < 6 + size) return;
      const mask = data.subarray(2, 6);
      if (type === 1) game.send(Buffer.from(data.subarray(6, 6 + size).map((b, i) => b ^ mask[i & 3])), GAME, '127.0.0.1');
      data = data.subarray(6 + size);
    }
  });
  socket.on('close', () => { if (phone === socket) { phone = null; console.log('Phone disconnected'); } });
});

game.on('message', reply => {
  if (phone && reply.length < 126) phone.write(Buffer.concat([Buffer.from([0x81, reply.length]), reply]));
});

server.on('error', e => {
  console.error(e.code === 'EADDRINUSE' ? `Port ${PORT} is in use. Is this program already open?` : e.message);
  process.exit(1);
});
server.listen(PORT, () => {
  console.log('On the iPhone (same Wi-Fi as this computer), open this address in Safari. If there are several, use the Wi-Fi one:\n');
  for (const [name, list] of Object.entries(networkInterfaces()))
    for (const a of list) if (a.family === 'IPv4' && !a.internal) console.log(`  http://${a.address}:${PORT}   (${name})`);
  console.log('\nKeep this window open while you fly.');
});
