const sensitiveKeys = new Set([
  "accessKey",
  "secretKey",
  "ak",
  "sk",
  "phone",
  "mobile",
  "token",
  "password"
]);

export function maskValue(value) {
  if (value === undefined || value === null) return value;
  const text = String(value);
  if (text.length <= 4) return "***";
  return `${text.slice(0, 2)}***${text.slice(-2)}`;
}

export function maskObject(input) {
  if (Array.isArray(input)) return input.map(maskObject);
  if (!input || typeof input !== "object") return input;

  const output = {};
  for (const [key, value] of Object.entries(input)) {
    if (sensitiveKeys.has(key)) {
      output[key] = maskValue(value);
    } else if (typeof value === "object") {
      output[key] = maskObject(value);
    } else {
      output[key] = value;
    }
  }
  return output;
}

export function removeSecretsFromText(text, secrets = []) {
  let result = String(text ?? "");
  for (const secret of secrets.filter(Boolean)) {
    result = result.split(secret).join(maskValue(secret));
  }
  return result;
}
