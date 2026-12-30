export class ApiError extends Error {
  constructor(
    message: string,
    readonly details: Record<string, string[]> = {},
  ) {
    super(message);
  }
}

const UNREACHABLE = "We couldn't reach the server. Please try again.";

/** Send a change to the API, with the token that proves it came from this website. */
export async function post(path: string, data: object = {}): Promise<void> {
  let response: Response;
  let body;
  try {
    const csrf = await fetch("/api/v1/auth/csrf");
    const token = (await csrf.json()).data.csrf_token;
    response = await fetch(`/api/v1/${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token },
      body: JSON.stringify(data),
    });
    body = await response.json();
  } catch {
    throw new ApiError(UNREACHABLE);
  }
  if (!response.ok) {
    throw new ApiError(body.error?.message ?? UNREACHABLE, body.error?.details);
  }
}
