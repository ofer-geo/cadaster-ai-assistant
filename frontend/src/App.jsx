import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useEffect, useRef, useState } from "react";
import MapPanel from "./MapPanel";
import "./App.css";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

if (!API_BASE_URL) {
  throw new Error("VITE_API_BASE_URL is not configured.");
}

const PARCEL_LINK_PREFIX = "#parcel-";

// Turn every parcel ID (PAR-123) in an answer into a markdown link,
// which is then rendered as a button that zooms the map to the parcel.
// Existing markdown links and inline code are left untouched.
function linkifyParcelIds(text) {
  return String(text ?? "").replace(
    /(`[^`]*`|\[[^\]]*\]\([^)]*\))|\b(PAR-\d+)\b/gi,
    (match, skipped, parcelUid) =>
      skipped
        ? skipped
        : `[${parcelUid}](${PARCEL_LINK_PREFIX}${parcelUid.toUpperCase()})`
  );
}

function featuresForParcel(geojson, parcelUid) {
  return (geojson?.features ?? []).filter(
    (feature) =>
      String(feature.properties?.parcel_uid ?? "").toUpperCase() ===
      parcelUid
  );
}

function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! Ask me anything about the cadastral data.",
    },
  ]);

  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [geojson, setGeojson] = useState({
    type: "FeatureCollection",
    features: [],
  });
  const [mapTitle, setMapTitle] = useState("Current Parcels");
  const messagesEndRef = useRef(null);

  const [selectedParcel, setSelectedParcel] = useState(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, isLoading]);

  useEffect(() => {
    async function loadCurrentParcels() {
      try {
        const response = await fetch(
          `${API_BASE_URL}/parcels/current/geojson`
        );

        if (!response.ok) {
          throw new Error("Failed to load parcels.");
        }

        const data = await response.json();
        setGeojson(data);
      } catch (error) {
        console.error(error);
      }
    }

    loadCurrentParcels();
  }, []);

  async function focusParcel(parcelUid) {
    if (selectedParcel?.parcelUid === parcelUid) {
      setSelectedParcel(null);
      return;
    }

    // The parcel may come from an earlier answer and not be on the map
    // right now: fetch its geometry and add it before zooming to it.
    if (featuresForParcel(geojson, parcelUid).length === 0) {
      try {
        const response = await fetch(
          `${API_BASE_URL}/parcels/geojson?uids=${encodeURIComponent(parcelUid)}`
        );

        if (!response.ok) {
          throw new Error(`Failed to load ${parcelUid}.`);
        }

        const data = await response.json();

        if (!data.features?.length) {
          return;
        }

        setGeojson((current) => {
          const existingIds = new Set(
            current.features.map((feature) => feature.id)
          );

          return {
            ...current,
            features: [
              ...current.features,
              ...data.features.filter(
                (feature) => !existingIds.has(feature.id)
              ),
            ],
          };
        });
      } catch (error) {
        console.error(error);
        return;
      }
    }

    setSelectedParcel({
      parcelUid,
      requestId: Date.now(),
    });
  }

  async function sendMessage() {
    const trimmedInput = input.trim();

    if (!trimmedInput || isLoading) {
      return;
    }

    const userMessage = {
      role: "user",
      text: trimmedInput,
    };

    setMessages((currentMessages) => [
      ...currentMessages,
      userMessage,
    ]);

    setInput("");
    setIsLoading(true);
    setSelectedParcel(null);

    try {
      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: trimmedInput,
          thread_id: "frontend-conversation-1",
        }),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          data.detail || "Sorry, I could not connect to the assistant."
        );
      }

      // Every answer that refers to parcels re-centres the map on them.
      if (data.geojson?.features?.length > 0) {
        const parcelCount = new Set(
          data.geojson.features.map(
            (feature) => feature.properties?.parcel_uid
          )
        ).size;

        setGeojson(data.geojson);
        setMapTitle(
          parcelCount === 1 ? "1 parcel" : `${parcelCount} parcels`
        );
      }

      const assistantMessage = {
        role: "assistant",
        text: data.answer,
      };

      setMessages((currentMessages) => [
        ...currentMessages,
        assistantMessage,
      ]);
    } catch (error) {
      console.error(error);

      const errorMessage = {
        role: "assistant",
        text: error.message,
      };

      setMessages((currentMessages) => [
        ...currentMessages,
        errorMessage,
      ]);
    } finally {
      setIsLoading(false);
    }
  }

  function handleKeyDown(event) {
    if (event.key === "Enter") {
      sendMessage();
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>Cadaster AI Assistant</h1>

        <p>
          Explore cadastral data using natural language. Ask about parcels,
          spatial relationships, statistics, and history.
        </p>

        <div className="example-questions">
          <span className="example-label">Try an example:</span>

          <button
            type="button"
            onClick={() =>
              setInput(
                "Can you show me the current approved parcels in District Mjini?"
              )
            }
          >
            Approved parcels in Mjini
          </button>

          <button
            type="button"
            onClick={() =>
              setInput("What overlaps exist in the cadastral database?")
            }
          >
            Cadastral overlaps
          </button>

          <button
            type="button"
            onClick={() =>
              setInput("Can you show me the history of parcel PAR-101?")
            }
          >
            PAR-101 history
          </button>
        </div>
      </header>

      <main className="main-layout">
        <section className="chat-panel">
          <div className="messages">
            {messages.map((message, index) => (
              <div
                key={index}
                className={`message ${message.role}`}
              >
                <span className="message-label">
                  {message.role === "user" ? "You" : "Assistant"}
                </span>
                <div className="message-content">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{
                      table: ({ children }) => (
                        <div className="table-wrapper">
                          <table>{children}</table>
                        </div>
                      ),

                      a: ({ href, children }) => {
                        if (!href?.startsWith(PARCEL_LINK_PREFIX)) {
                          return (
                            <a href={href} target="_blank" rel="noreferrer">
                              {children}
                            </a>
                          );
                        }

                        const parcelUid = href.slice(
                          PARCEL_LINK_PREFIX.length
                        );

                        return (
                          <button
                            type="button"
                            className={
                              selectedParcel?.parcelUid === parcelUid
                                ? "parcel-link selected"
                                : "parcel-link"
                            }
                            onClick={() => focusParcel(parcelUid)}
                            title={`Zoom to ${parcelUid}`}
                          >
                            {children}
                          </button>
                        );
                      },
                    }}
                  >
                    {message.role === "assistant"
                      ? linkifyParcelIds(message.text)
                      : message.text}
                  </ReactMarkdown>
                </div>
              </div>
            ))}

            {isLoading && (
              <div className="message assistant">
                <div className="typing-indicator">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="input-area">
            <input
              type="text"
              value={input}
              placeholder="Ask about a parcel..."
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading}
            />

            <button
              onClick={sendMessage}
              disabled={isLoading}
            >
              {isLoading ? "Sending..." : "Send"}
            </button>
          </div>
        </section>
        <section className="map-panel">
          <MapPanel
            geojson={geojson}
            title={mapTitle}
            selectedParcel={selectedParcel}
          />
        </section>
      </main>
    </div>
  );
}

export default App;