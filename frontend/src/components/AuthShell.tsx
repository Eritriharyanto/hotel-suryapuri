import { Container } from "./ui";

export function AuthShell({ title, intro, children }: { title: string; intro?: string; children: React.ReactNode }) {
  return (
    <Container className="grid place-items-center py-12 sm:py-20">
      <div className="w-full max-w-md">
        <h1 className="text-4xl">{title}</h1>
        {intro && <p className="mt-3 text-slate">{intro}</p>}
        <div className="mt-8 space-y-5">{children}</div>
      </div>
    </Container>
  );
}
