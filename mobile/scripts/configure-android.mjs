import fs from "node:fs";
import path from "node:path";
import sharp from "sharp";

const ROOT = path.resolve(process.cwd());
const MANIFEST_PATH = path.join(
  ROOT,
  "android",
  "app",
  "src",
  "main",
  "AndroidManifest.xml",
);
const RES_DIR = path.join(ROOT, "android", "app", "src", "main", "res");
const ICON_SVG = path.join(ROOT, "assets", "icon.svg");

// 1. Add required permissions & optional hardware features to AndroidManifest.xml
if (!fs.existsSync(MANIFEST_PATH)) {
  throw new Error(`AndroidManifest.xml not found at ${MANIFEST_PATH}`);
}

let manifest = fs.readFileSync(MANIFEST_PATH, "utf8");
const additions = [
  `<uses-permission android:name="android.permission.CAMERA" />`,
  `<uses-permission android:name="android.permission.VIBRATE" />`,
  `<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />`,
  `<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />`,
  `<uses-feature android:name="android.hardware.camera" android:required="false" />`,
  `<uses-feature android:name="android.hardware.camera.autofocus" android:required="false" />`,
  `<uses-feature android:name="android.hardware.sensor.compass" android:required="false" />`,
];

const toInsert = additions.filter((line) => !manifest.includes(line));
if (toInsert.length > 0) {
  manifest = manifest.replace(
    "</manifest>",
    `    ${toInsert.join("\n    ")}\n</manifest>`,
  );
  fs.writeFileSync(MANIFEST_PATH, manifest, "utf8");
  console.log(`Patched AndroidManifest.xml (+${toInsert.length} entries)`);
} else {
  console.log("AndroidManifest.xml already configured");
}

// 2. Generate crisp Sacred Geometry PNG launcher icons for all Android densities
const svgBuf = fs.readFileSync(ICON_SVG);
const densities = [
  { folder: "mipmap-mdpi", launcher: 48, foreground: 108 },
  { folder: "mipmap-hdpi", launcher: 72, foreground: 162 },
  { folder: "mipmap-xhdpi", launcher: 96, foreground: 216 },
  { folder: "mipmap-xxhdpi", launcher: 144, foreground: 324 },
  { folder: "mipmap-xxxhdpi", launcher: 192, foreground: 432 },
];

for (const d of densities) {
  const dir = path.join(RES_DIR, d.folder);
  fs.mkdirSync(dir, { recursive: true });
  await sharp(svgBuf)
    .resize(d.launcher, d.launcher)
    .png()
    .toFile(path.join(dir, "ic_launcher.png"));
  await sharp(svgBuf)
    .resize(d.launcher, d.launcher)
    .png()
    .toFile(path.join(dir, "ic_launcher_round.png"));

  // Safe padded foreground for adaptive icons
  const inner = Math.round(d.foreground * 0.68);
  const pad = Math.round((d.foreground - inner) / 2);
  const innerBuf = await sharp(svgBuf).resize(inner, inner).png().toBuffer();
  await sharp({
    create: {
      width: d.foreground,
      height: d.foreground,
      channels: 4,
      background: { r: 13, g: 16, b: 22, alpha: 1 },
    },
  })
    .composite([{ input: innerBuf, top: pad, left: pad }])
    .png()
    .toFile(path.join(dir, "ic_launcher_foreground.png"));
}

// 3. Set Obsidian Dark adaptive icon background color
const bgXmlPath = path.join(RES_DIR, "values", "ic_launcher_background.xml");
fs.mkdirSync(path.dirname(bgXmlPath), { recursive: true });
fs.writeFileSync(
  bgXmlPath,
  `<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#0D1016</color>\n</resources>\n`,
  "utf8",
);
console.log("Generated Gajkesari Sacred Geometry Android icons successfully.");
