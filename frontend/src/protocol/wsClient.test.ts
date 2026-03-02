import { createWsClient } from "./wsClient";

type SocketMessageHandler = ((event: MessageEvent<string>) => void) | null;

class MockWebSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  static instances: MockWebSocket[] = [];

  public readonly url: string;
  public readonly sent: string[] = [];
  public readyState = MockWebSocket.OPEN;
  public onopen: (() => void) | null = null;
  public onmessage: SocketMessageHandler = null;
  public onclose: (() => void) | null = null;
  public onerror: (() => void) | null = null;

  constructor(url: string | URL) {
    this.url = String(url);
    MockWebSocket.instances.push(this);
  }

  send(data: string): void {
    this.sent.push(data);
  }
}

describe("createWsClient", () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("connects to /ws/chat and emits backend-compatible outbound messages", () => {
    const client = createWsClient();

    client.send("hello", "conv-1");
    client.cancel("run-1");
    client.newConversation();

    expect(MockWebSocket.instances).toHaveLength(1);
    const socket = MockWebSocket.instances[0];
    expect(socket.url).toMatch(/\/ws\/chat$/);
    expect(socket.sent.map((payload) => JSON.parse(payload))).toEqual([
      { type: "send", content: "hello", conversation_id: "conv-1" },
      { type: "cancel", run_id: "run-1" },
      { type: "new_conversation" }
    ]);
  });
});
