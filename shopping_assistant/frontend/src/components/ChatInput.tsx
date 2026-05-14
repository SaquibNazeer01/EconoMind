import { FormEvent, useState } from "react";

interface Props {
  onSend: (message: string, options: { includeImage: boolean }) => void;
}

export function ChatInput({ onSend }: Props) {
  const [value, setValue] = useState("");
  const [includeImage, setIncludeImage] = useState(true);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!value.trim()) {
      return;
    }
    onSend(value.trim(), { includeImage });
    setValue("");
  };

  return (
    <form className="chat-input" onSubmit={handleSubmit}>
      <input
        type="text"
        placeholder="Ask for gadgets, fashion, deals..."
        value={value}
        onChange={(event) => setValue(event.target.value)}
      />
      <label className="image-toggle">
        <input
          type="checkbox"
          checked={includeImage}
          onChange={(event) => setIncludeImage(event.target.checked)}
        />
        Product card
      </label>
      <button type="submit">Send</button>
    </form>
  );
}
