// Visual + sound effects shared by the Dashboard and Settings pages.
//
// Sounds are imported (so Vite bundles them with content-hashed names) and each
// file is loaded lazily, the first time it is played, then reused. Previously
// every page render created new Audio objects, and all files were downloaded
// on page load even if nothing was ever deleted.
import confetti from 'canvas-confetti';

// Sounds from the Minecraft Wiki: https://minecraft.wiki/w/Category:Explosion_sounds
// and https://minecraft.wiki/w/Category:Firework_sounds
import explosion1 from './sounds/Explosion1.ogg';
import explosion2 from './sounds/Explosion2.ogg';
import explosion3 from './sounds/Explosion3.ogg';
import explosion4 from './sounds/Explosion4.ogg';
import fireworkBlast from './sounds/Firework_blast.ogg';
import fireworkBlastFar from './sounds/Firework_blast_far.ogg';
import fireworkLargeBlast from './sounds/Firework_large_blast.ogg';
import fireworkLargeBlastFar from './sounds/Firework_large_blast_far.ogg';

const SOUNDS = {
  explosion: { volume: 0.1, urls: [explosion1, explosion2, explosion3, explosion4] },
  firework: { volume: 0.2, urls: [fireworkBlastFar, fireworkBlast, fireworkLargeBlastFar, fireworkLargeBlast] },
};

const players = new Map();

function playRandomSound(name) {
  const { volume, urls } = SOUNDS[name];
  const url = urls[Math.floor(Math.random() * urls.length)];
  if (!players.has(url)) players.set(url, Object.assign(new Audio(url), { volume }));
  const audio = players.get(url);
  audio.currentTime = 0;
  audio.play().catch(() => {}); // decorative: ignore autoplay restrictions
}

const MONEY_SHAPES = ['💸', '💵', '💶', '💴', '💷', '🪙', '💰', '💳', '💲'];
let moneyShapes; // created on first use: shapeFromText draws on a canvas

/** Position of a click or touch, as a fraction of the viewport (confetti's origin). */
function origin(event) {
  const point = event.type === 'touchend' ? event.changedTouches[0] : event;
  return { x: point.clientX / window.innerWidth, y: point.clientY / window.innerHeight };
}

/** Coin explosion, used when a transaction is deleted. */
export function moneyBlast(event) {
  moneyShapes ??= MONEY_SHAPES.map(text => confetti.shapeFromText({ text, scalar: 1 }));
  playRandomSound('explosion');
  for (let startVelocity = 16; startVelocity <= 32; startVelocity += 8) {
    for (let scalar = 1; scalar <= 8; scalar *= 2) {
      confetti({
        shapes: moneyShapes, spread: 360, startVelocity, scalar, decay: 0.99, gravity: 0.33,
        particleCount: 16 / scalar, origin: origin(event),
      });
    }
  }
}

/** Firework, used when a tag is deleted. */
export function fireworkBlastEffect(event) {
  playRandomSound('firework');
  for (let startVelocity = 8; startVelocity <= 16; startVelocity += 4) {
    for (let scalar = 0.5; scalar <= 2; scalar *= 2) {
      confetti({
        spread: 360, startVelocity, scalar, decay: 0.99, gravity: 0.33,
        particleCount: 8 / scalar, origin: origin(event),
      });
    }
  }
}
