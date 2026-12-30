import type { Article } from "./api";
import { TONES, posterArt, tornEdge } from "./posters";

export const POSTER = { width: 1080, height: 1350 };
const PAPER_TOP = 800, SIDE = 64;

/** Break words into lines no wider than this. A single long word is allowed to stand alone. */
export function wrap(text: string, width: number, measure: (text: string) => number): string[] {
  const lines: string[] = [];
  for (const word of text.trim().split(/\s+/)) {
    const last = lines[lines.length - 1];
    if (last !== undefined && measure(`${last} ${word}`) <= width) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines;
}

/** Draw a picture to share, from our own artwork and the headline. No publisher photograph is used. */
export async function drawPoster(canvas: HTMLCanvasElement, article: Article, print: number) {
  const { width, height } = POSTER;
  const image = new Image();
  image.src = posterArt(print);
  await Promise.all([image.decode(), document.fonts.load("800 80px Geist"), document.fonts.load("600 30px Geist")]);
  canvas.width = width;
  canvas.height = height;
  const pen = canvas.getContext("2d");
  if (!pen) throw new Error("Drawing is unavailable");
  pen.fillStyle = TONES[print].ground;
  pen.fillRect(0, 0, width, height);
  pen.drawImage(image, 70, -40, 940, 940);

  pen.fillStyle = "#efe5d0";
  pen.beginPath();
  tornEdge(article.id).forEach((y, i, all) => pen.lineTo(i / (all.length - 1) * width, PAPER_TOP + y * 34));
  pen.lineTo(width, height);
  pen.lineTo(0, height);
  pen.fill();

  pen.fillStyle = "#111";
  pen.textBaseline = "alphabetic";
  const room = height - PAPER_TOP - 34 - 170;
  let size = 104, lines: string[] = [];
  for (; size >= 40; size -= 4) {
    pen.font = `800 ${size}px Geist, Arial, sans-serif`;
    pen.letterSpacing = `${-size * .045}px`;
    lines = wrap(article.title, width - SIDE * 2, text => pen.measureText(text).width);
    if (lines.length * size * .98 <= room && lines.every(line => pen.measureText(line).width <= width - SIDE * 2)) break;
  }
  const top = PAPER_TOP + 34 + 40;
  lines.forEach((line, i) => pen.fillText(line, SIDE, top + size * (.8 + i * .98)));

  pen.save();
  pen.translate(SIDE, height - 104);
  pen.scale(1.3, 1.3);
  pen.transform(1, 0, Math.tan(-11 * Math.PI / 180), 1, 0, 0);
  pen.translate(4, 0);
  for (const shape of ["M37 3H14C8 3 4 7 4 13h22C32 13 36 9 37 3Z", "M4 15h22c6 0 10 4 10 10H14C8 25 4 21 4 15Z", "M3 37h23c6 0 10-4 10-10H14C8 27 4 31 3 37Z"])
    pen.fill(new Path2D(shape));
  pen.restore();
  pen.font = "800 40px Geist, Arial, sans-serif";
  pen.letterSpacing = "-1.6px";
  pen.fillText("Synaptix", SIDE + 66, height - 64);
  pen.font = "600 27px Geist, Arial, sans-serif";
  pen.letterSpacing = "0px";
  pen.textAlign = "right";
  pen.fillText(`Reported by ${article.source}`, width - SIDE, height - 66, 560);
  pen.textAlign = "left";
}
