const handlers: Record<string, () => void> = {};

export function dispatch(name: string) {
  (handlers as any)[name]?.();
  return require("./" + name);
}

export function onCreate() {}
