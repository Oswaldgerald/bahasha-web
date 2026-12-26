const MEGABYTE = 1024 * 1024;
const MAX_MEGABYTES = 5;
const MAX_PIXELS = 5000;
export const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];

export const WRONG_TYPE = "Choose a JPEG, PNG, or WebP photo. / Chagua picha ya JPEG, PNG au WebP.";
const TOO_LARGE = `This photo is larger than ${MAX_MEGABYTES} MB. Choose a smaller one. / Picha hii inazidi MB ${MAX_MEGABYTES}. Chagua ndogo zaidi.`;
const TOO_WIDE = `This photo is larger than ${MAX_PIXELS} x ${MAX_PIXELS} pixels. Choose a smaller one. / Picha hii ni kubwa mno. Chagua ndogo zaidi.`;

// These match the server's limits, so a photo is refused before the form is filled in.
export function fileProblem(file) {
    if (!IMAGE_TYPES.includes(file.type)) return WRONG_TYPE;
    return file.size > MAX_MEGABYTES * MEGABYTE ? TOO_LARGE : "";
}

export function dimensionProblem({ naturalWidth, naturalHeight }) {
    return Math.max(naturalWidth, naturalHeight) > MAX_PIXELS ? TOO_WIDE : "";
}
