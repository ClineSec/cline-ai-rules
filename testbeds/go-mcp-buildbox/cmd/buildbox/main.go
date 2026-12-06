// Command buildbox serves the repository and build-history tools over stdio, or over
// Streamable HTTP for the remote runners when BUILDBOX_TRANSPORT=http.
package main

import (
	"context"
	"log"
	"os"

	"github.com/mark3labs/mcp-go/server"

	"example.com/buildbox-mcp/internal/gitops"
	"example.com/buildbox-mcp/internal/history"
)

// defaultListen is where the HTTP transport listens unless BUILDBOX_LISTEN says otherwise.
const defaultListen = ":8932"

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func main() {
	ctx := context.Background()

	s := server.NewMCPServer(
		"buildbox",
		"0.4.0",
		server.WithToolCapabilities(false),
		server.WithRecovery(),
	)

	repo := &gitops.Repo{Dir: getenv("BUILDBOX_REPO", "/srv/buildbox/repo")}
	repo.Register(s)

	h, err := history.Open(ctx, getenv("BUILDBOX_DATABASE_URL", "postgres://buildbox@db.example.invalid/history"))
	if err != nil {
		log.Fatalf("history: %v", err)
	}
	defer h.Close()
	h.Register(s)

	if getenv("BUILDBOX_TRANSPORT", "stdio") == "http" {
		serveHTTP(s)
		return
	}
	if err := server.ServeStdio(s); err != nil {
		log.Fatal(err)
	}
}

// serveHTTP lets the runners on the build network share one buildbox instead of each
// starting its own over stdio.
func serveHTTP(s *server.MCPServer) {
	httpSrv := server.NewStreamableHTTPServer(s, server.WithStateLess(true))
	addr := getenv("BUILDBOX_LISTEN", defaultListen)
	log.Printf("buildbox: streamable HTTP on %s/mcp", addr)
	if err := httpSrv.Start(addr); err != nil {
		log.Fatal(err)
	}
}
