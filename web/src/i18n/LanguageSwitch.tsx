/**
 * The athlete's choice of the app's language, in the header.
 */
import { catalogue } from "./catalogue";
import { isLanguage, LANGUAGE_NAMES, type Language } from "./language";
import { useLanguage, useMessages } from "./LanguageProvider";

const MESSAGES = catalogue({ label: "Language" }, { label: "Langue" });

/**
 * Show the languages, the current one chosen; choosing another changes the app at once
 * and keeps the choice in the browser.
 *
 * @returns The choice.
 */
export function LanguageSwitch() {
  const { language, choose } = useLanguage();
  const messages = useMessages(MESSAGES);
  return (
    <label className="flex items-center gap-2 text-sm">
      <span className="sr-only">{messages.label}</span>
      <select
        aria-label={messages.label}
        value={language}
        onChange={(event) => {
          const chosen = event.target.value;
          if (isLanguage(chosen)) {
            choose(chosen);
          }
        }}
        className="h-8 rounded-md border border-border bg-card px-2 text-sm"
      >
        {(Object.entries(LANGUAGE_NAMES) as [Language, string][]).map(([value, name]) => (
          <option key={value} value={value} lang={value}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
