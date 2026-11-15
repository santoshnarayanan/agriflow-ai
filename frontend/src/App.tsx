import { useState } from "react";
import { AssistantScreen } from "./components/AssistantScreen";
import { ChatScreen } from "./components/ChatScreen";
import { FieldsScreen } from "./components/FieldsScreen";
import { PhotoScreen } from "./components/PhotoScreen";
import { SoilReportScreen } from "./components/SoilReportScreen";

type ScreenId = "chat" | "fields" | "assistant" | "photo" | "soil";

const SCREENS: { id: ScreenId; label: string }[] = [
  { id: "chat", label: "Chat" },
  { id: "fields", label: "Fields" },
  { id: "assistant", label: "Assistant" },
  { id: "photo", label: "Photo check" },
  { id: "soil", label: "Soil report" },
];

export function App() {
  const [screen, setScreen] = useState<ScreenId>("chat");

  return (
    <div className="app">
      <header className="topbar">
        <h1>AGRIFLOW-AI</h1>
        <nav className="tabs" aria-label="Main">
          {SCREENS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={item.id === screen ? "tab active" : "tab"}
              aria-current={item.id === screen ? "page" : undefined}
              onClick={() => setScreen(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="content">
        {screen === "chat" && <ChatScreen />}
        {screen === "fields" && <FieldsScreen />}
        {screen === "assistant" && <AssistantScreen />}
        {screen === "photo" && <PhotoScreen />}
        {screen === "soil" && <SoilReportScreen />}
      </main>
    </div>
  );
}
