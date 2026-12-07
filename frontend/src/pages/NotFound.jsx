import { Brand } from "../components/Brand.jsx";
export default function NotFound() {
  return (
    <main className="data-page">
      <Brand />
      <h1>
        This page
        <br />
        isn’t in the notes.
      </h1>
      <p>Return to the assistant and pick up where you left off.</p>
      <a className="link" href="/">
        Go to the homepage
      </a>
    </main>
  );
}
