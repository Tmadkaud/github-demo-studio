// Language of the video (from the timeline) and the matching typography.
// fr: non-breaking space before ? ! : ; » and after «. Every language: no line
// break at the hyphen of compound words (word joiners around it).
import { createContext, createElement, useContext } from "react";

const LangCtx = createContext("fr");

export function LangProvider({ lang, children }) {
  return createElement(LangCtx.Provider, { value: lang || "fr" }, children);
}

export function useLang() {
  return useContext(LangCtx);
}

export function typo(text, lang) {
  if (typeof text !== "string") return text;
  let s = text;
  if (lang === "fr") {
    s = s.replace(/ ([?!:;»])/g, "\u00A0$1").replace(/« /g, "«\u00A0");
  }
  return s.replace(/([A-Za-zÀ-ÿ])-([A-Za-zÀ-ÿ])/g, "$1\u2060-\u2060$2");
}

export function useTypo() {
  const lang = useContext(LangCtx);
  return (s) => typo(s, lang);
}
