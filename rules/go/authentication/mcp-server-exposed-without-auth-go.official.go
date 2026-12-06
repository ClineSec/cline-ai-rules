package main

import (
	"cmp"
	"context"
	"log"
	"net/http"
	"os"

	"github.com/modelcontextprotocol/go-sdk/auth"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

var tools = mcp.NewServer(&mcp.Implementation{Name: "cluster-tools", Version: "1.0.0"}, nil)

func verifyToken(ctx context.Context, token string, req *http.Request) (*auth.TokenInfo, error) {
	return nil, auth.ErrInvalidToken
}

// The streamable handler served straight on every interface.
func serveStreamable() {
	handler := mcp.NewStreamableHTTPHandler(func(r *http.Request) *mcp.Server { return tools }, nil)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", handler))
}

func serveSSE() {
	handler := mcp.NewSSEHandler(func(*http.Request) *mcp.Server { return tools }, &mcp.SSEOptions{})
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe("0.0.0.0:8080", handler))
}

func serveInline() {
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server {
		return tools
	}, nil)))
}

// Mounted on a mux that is served on every interface.
func serveMux() {
	mux := http.NewServeMux()
	mux.Handle("/mcp", mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil))
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {})
	addr := cmp.Or(os.Getenv("ADDR"), ":8080")
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(addr, mux))
}

func serveMuxVar() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, &mcp.StreamableHTTPOptions{Stateless: true})
	mux := http.NewServeMux()
	mux.Handle("/mcp", h)
	srv := &http.Server{
		Handler: mux,
		// ruleid: mcp-server-exposed-without-auth-go
		Addr: ":8080",
	}
	log.Fatal(srv.ListenAndServe())
}

func serveDefaultMux() {
	http.Handle("/mcp", mcp.NewSSEHandler(func(*http.Request) *mcp.Server { return tools }, nil))
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", nil))
}

func serveTLS() {
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServeTLS(":8443", "cert.pem", "key.pem", handler))
}

// Cross-origin protection blocks browsers, not a direct client.
func serveCrossOrigin() {
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, &mcp.StreamableHTTPOptions{
		CrossOriginProtection: http.NewCrossOriginProtection(),
	})
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", handler))
}

// ---- near misses ----

// The SDK's bearer-token middleware, inline or as a reassignment.
func serveBearer() {
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil)
	protected := auth.RequireBearerToken(verifyToken, nil)(handler)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", protected))
}

func serveBearerReassigned() {
	var handler http.Handler = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil)
	handler = auth.RequireBearerToken(verifyToken, nil)(handler)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", handler))
}

// Wrapped only when a key is configured: the code can't tell which way it runs.
func serveMaybeWrapped() {
	var handler http.Handler
	handler = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil)
	if os.Getenv("MCP_API_KEY") != "" {
		handler = withAPIKey(handler)
	}
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", handler))
}

func serveBearerOnMux() {
	mux := http.NewServeMux()
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil)
	mux.Handle("/mcp", auth.RequireBearerToken(verifyToken, nil)(handler))
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", mux))
}

// The handler built inside the middleware call.
func serveBearerInline() {
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", auth.RequireBearerToken(verifyToken, nil)(mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server {
		return tools
	}, nil))))
}

func serveWrappedAtBuild() {
	handler := withAPIKey(mcp.NewSSEHandler(func(*http.Request) *mcp.Server { return tools }, nil))
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", handler))
}

// Your own middleware around the whole mux.
func serveWrappedMux() {
	mux := http.NewServeMux()
	mux.Handle("/mcp", mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil))
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", withAPIKey(mux)))
}

// getServer refuses the request: the handler answers 400 when it returns nil.
func serveGatedGetServer() {
	handler := mcp.NewStreamableHTTPHandler(func(r *http.Request) *mcp.Server {
		if r.Header.Get("X-Api-Key") != os.Getenv("MCP_API_KEY") {
			return nil
		}
		return tools
	}, nil)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", handler))
}

func serveLoopback() {
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return tools }, nil)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe("127.0.0.1:8080", handler))
}

func serveStdio(ctx context.Context) error {
	// ok: mcp-server-exposed-without-auth-go
	return tools.Run(ctx, &mcp.StdioTransport{})
}

func withAPIKey(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Api-Key") != os.Getenv("MCP_API_KEY") {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		next.ServeHTTP(w, r)
	})
}
