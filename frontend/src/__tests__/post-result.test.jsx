import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PostResult } from "@/components/post/post-result";

describe("PostResult", () => {
  it("toggles LinkedIn feed fold preview and expands on see more", async () => {
    const longText = `${"A".repeat(80)}\n\n${"B".repeat(220)}`;
    render(
      <PostResult
        postId={null}
        text={longText}
        hashtags={["ai"]}
        score={null}
        analysis={null}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: /linkedin preview/i }));

    expect(screen.getByText(/Opening line fits before LinkedIn's 210-char fold/i)).toBeInTheDocument();
    const seeMore = screen.getByRole("button", { name: /…see more/i });
    await userEvent.click(seeMore);
    expect(screen.getByRole("button", { name: /show less/i })).toBeInTheDocument();
  });
});
