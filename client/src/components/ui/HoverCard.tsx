import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

const OPEN_DELAY = 120; // ms; avoids flicker when the pointer just passes over
const CLOSE_DELAY = 150; // ms; time to move the pointer from the trigger onto the card
const GAP = 6; // px between trigger and card
const MARGIN = 8; // px kept free at the viewport edges
const MAX_WIDTH = 448;
const MAX_HEIGHT = 360;

interface Position {
  left: number;
  width: number;
  maxHeight: number;
  top?: number; // card below the trigger
  bottom?: number; // card above the trigger
}

/** Place the card on the side of the trigger with more room, inside the viewport. */
function place(trigger: HTMLElement): Position {
  const r = trigger.getBoundingClientRect();
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(MAX_WIDTH, vw - 2 * MARGIN);
  const left = Math.min(Math.max(r.left, MARGIN), vw - width - MARGIN);
  const below = vh - r.bottom - GAP - MARGIN;
  const above = r.top - GAP - MARGIN;
  return below >= 240 || below >= above
    ? { left, width, top: r.bottom + GAP, maxHeight: Math.min(MAX_HEIGHT, below) }
    : { left, width, bottom: vh - r.top + GAP, maxHeight: Math.min(MAX_HEIGHT, above) };
}

export interface HoverCardTriggerProps {
  ref: (el: HTMLButtonElement | null) => void;
  "aria-expanded": boolean;
  "aria-controls": string;
  onClick: () => void;
  onKeyDown: (e: KeyboardEvent) => void;
}

interface HoverCardProps {
  /** Renders the trigger button. Spread `props` onto it. */
  trigger: (props: HoverCardTriggerProps) => ReactNode;
  label: string; // accessible name of the card
  children: () => ReactNode; // card content, only rendered while open
}

/**
 * Rich tooltip for a button.
 * - Opens on hover or keyboard focus; stays open while the pointer is over the card,
 *   so long content can be scrolled.
 * - Click / Enter pins it open (this is also how it works on touch screens).
 * - Down arrow moves focus into the card; Escape closes it and returns to the button.
 * - Closes when focus or the pointer leaves both, or on a click elsewhere.
 *
 * The card is rendered at the end of <body> with fixed positioning: scroll areas cannot
 * clip it, it never makes the page taller, and opening it is not announced by live
 * regions such as the chat log.
 */
export default function HoverCard({ trigger, label, children }: HoverCardProps) {
  const id = useId();
  const triggerEl = useRef<HTMLButtonElement | null>(null);
  const cardEl = useRef<HTMLDivElement>(null);
  const timer = useRef<number>();
  const [pos, setPos] = useState<Position | null>(null); // null = closed
  const [pinned, setPinned] = useState(false);
  const isOpen = pos !== null;

  const clearTimer = () => window.clearTimeout(timer.current);
  const later = (fn: () => void, ms: number) => {
    clearTimer();
    timer.current = window.setTimeout(fn, ms);
  };
  const inside = (node: EventTarget | null) =>
    node instanceof Node && (!!triggerEl.current?.contains(node) || !!cardEl.current?.contains(node));

  const open = useCallback(() => {
    clearTimer();
    if (triggerEl.current) setPos(place(triggerEl.current));
  }, []);

  const close = useCallback(() => {
    clearTimer();
    setPos(null);
    setPinned(false);
  }, []);

  // While open: follow the button when anything scrolls or the window resizes,
  // and close on a click or tap anywhere else.
  useEffect(() => {
    if (!isOpen) return;
    const update = () => triggerEl.current && setPos(place(triggerEl.current));
    const onPointerDown = (e: PointerEvent) => !inside(e.target) && close();
    window.addEventListener("scroll", update, true);
    window.addEventListener("resize", update);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      window.removeEventListener("scroll", update, true);
      window.removeEventListener("resize", update);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [isOpen, close]);

  useEffect(() => clearTimer, []);

  function closeAndRefocus() {
    close();
    triggerEl.current?.focus();
  }

  // Shared by the button and the card: the card is a child in the React tree, so
  // pointer and focus events from it arrive here too.
  const pointerAndFocus = {
    onMouseEnter: () => (isOpen ? clearTimer() : later(open, OPEN_DELAY)),
    onMouseLeave: () => !pinned && later(close, CLOSE_DELAY),
    onFocus: () => !isOpen && open(),
    onBlur: (e: FocusEvent) => !inside(e.relatedTarget) && close(),
  };

  const triggerProps: HoverCardTriggerProps = {
    ref: (el) => (triggerEl.current = el),
    "aria-expanded": isOpen,
    "aria-controls": id,
    onClick: () => {
      if (pinned) close();
      else {
        open();
        setPinned(true);
      }
    },
    onKeyDown: (e) => {
      if (!isOpen) return;
      if (e.key === "Escape") {
        e.preventDefault();
        close();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        cardEl.current?.focus();
      }
    },
  };

  return (
    <span className="inline-flex max-w-full" {...pointerAndFocus}>
      {trigger(triggerProps)}
      {pos &&
        createPortal(
          <div
            ref={cardEl}
            id={id}
            role="region"
            aria-label={label}
            tabIndex={-1} // focusable (Down arrow), so the keyboard can scroll long content
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.preventDefault();
                closeAndRefocus();
              } else if (e.key === "Tab") {
                // Return to the button; plain Tab then continues to whatever comes after it.
                closeAndRefocus();
                if (e.shiftKey) e.preventDefault();
              }
            }}
            style={{
              position: "fixed",
              left: pos.left,
              width: pos.width,
              maxHeight: pos.maxHeight,
              top: pos.top,
              bottom: pos.bottom,
            }}
            className="z-50 overflow-y-auto rounded-xl border border-line bg-white p-3 text-left text-[13px] leading-relaxed text-charcoal/90 shadow-xl shadow-charcoal/15 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
          >
            {children()}
          </div>,
          document.body,
        )}
    </span>
  );
}
