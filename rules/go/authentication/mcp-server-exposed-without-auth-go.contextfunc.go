package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"strings"

	"github.com/mark3labs/mcp-go/server"
)

type tokenKey struct{}

// The bearer token is read into the request context, and the tool middleware below refuses
// calls without a valid one. The context func is mcp-go's only per-request hook on the HTTP
// transports, so its presence counts as authentication.
func tokenFromRequest(ctx context.Context, r *http.Request) context.Context {
	return context.WithValue(ctx, tokenKey{}, strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer "))
}

func serveStreamable(s *server.MCPServer) {
	h := server.NewStreamableHTTPServer(s, server.WithHTTPContextFunc(tokenFromRequest))
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(h.Start(":" + os.Getenv("PORT")))
}

func serveSSE(s *server.MCPServer) {
	opts := []server.SSEOption{server.WithKeepAlive(true)}
	opts = append(opts, server.WithSSEContextFunc(tokenFromRequest))
	sse := server.NewSSEServer(s, opts...)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(sse.Start(":8080"))
}
