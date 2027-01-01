export class ApiError extends Error {
  constructor(
    message: string,
    readonly details: Record<string, string[]> = {},
  ) {
    super(message);
  }
}

const UNREACHABLE = "We couldn't reach the server. Please try again.";

async function send<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  let body;
  try {
    response = await fetch(`/api/v1/${path}`, options);
    body = await response.json();
  } catch {
    throw new ApiError(UNREACHABLE);
  }
  if (!response.ok) {
    throw new ApiError(body.error?.message ?? UNREACHABLE, body.error?.details);
  }
  return body.data;
}

export function get<T>(path: string): Promise<T> {
  return send<T>(path);
}

/** Send a change to the API, with the token that proves it came from this website. */
async function change<T>(method: "POST" | "DELETE", path: string, data: object): Promise<T> {
  const { csrf_token } = await send<{ csrf_token: string }>("auth/csrf");
  return send<T>(path, {
    method,
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf_token },
    body: JSON.stringify(data),
  });
}

export function post<T = object>(path: string, data: object = {}): Promise<T> {
  return change<T>("POST", path, data);
}

export function remove(path: string): Promise<object> {
  return change("DELETE", path, {});
}
