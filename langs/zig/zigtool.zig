//! Zig's own tokenizer, parser and formatter for cards.
const std = @import("std");
const gpa = std.heap.wasm_allocator;
var result: std.ArrayList(u8) = .empty;

export fn alloc(n: usize) ?[*]u8 {
    const s = gpa.allocSentinel(u8, n, 0) catch return null;
    return s.ptr;
}
export fn release(p: [*:0]u8, n: usize) void {
    gpa.free(p[0..n :0]);
}
export fn resultPtr() [*]const u8 {
    return result.items.ptr;
}

const Class = enum(u32) { plain, keyword, string, number, builtin, comment, call, type, primitive };

fn put(class: Class, start: usize, end: usize) !void {
    if (class == .plain or start >= end) return;
    const row = [3]u32{ @intFromEnum(class), @intCast(start), @intCast(end) };
    try result.appendSlice(gpa, std.mem.asBytes(&row));
}

fn comments(src: []const u8, from: usize, to: usize) !void {
    var i = from;
    while (std.mem.findPos(u8, src[0..to], i, "//")) |s| {
        const e = std.mem.findScalarPos(u8, src[0..to], s, '\n') orelse to;
        try put(.comment, s, e);
        i = e;
    }
}

/// Rows of (class, start, end) as u32; returns the byte length, or -1.
export fn highlight(p: [*:0]const u8, n: usize) i32 {
    return hl(p[0..n :0]) catch -1;
}
fn hl(src: [:0]const u8) !i32 {
    result.clearRetainingCapacity();
    var t = std.zig.Tokenizer.init(src);
    var prev: usize = 0;
    var tok = t.next();
    while (true) {
        try comments(src, prev, tok.loc.start);
        if (tok.tag == .eof) break;
        const next = t.next();
        const s = src[tok.loc.start..tok.loc.end];
        try put(switch (tok.tag) {
            .doc_comment, .container_doc_comment => .comment,
            .string_literal, .multiline_string_literal_line, .char_literal => .string,
            .number_literal => .number,
            .builtin => .builtin,
            .identifier => if (std.zig.primitives.isPrimitive(s)) .primitive else if (next.tag == .l_paren) .call else if (s[0] >= 'A' and s[0] <= 'Z') .type else .plain,
            else => if (std.zig.Token.keywords.has(s)) .keyword else .plain,
        }, tok.loc.start, tok.loc.end);
        prev = tok.loc.end;
        tok = next;
    }
    return @intCast(result.items.len);
}

/// Formatted source, or on a syntax error "line:column: message" lines as a negative length.
export fn format(p: [*:0]const u8, n: usize) i32 {
    return fmt(p[0..n :0]) catch 0;
}
fn fmt(src: [:0]const u8) !i32 {
    result.clearRetainingCapacity();
    var tree = try std.zig.Ast.parse(gpa, src, .{ .mode = .zig });
    defer tree.deinit(gpa);
    if (tree.errors.len == 0) {
        const s = try tree.renderAlloc(gpa);
        defer gpa.free(s);
        try result.appendSlice(gpa, s);
        return @intCast(result.items.len);
    }
    var w: std.Io.Writer.Allocating = .init(gpa);
    defer w.deinit();
    for (tree.errors) |e| {
        if (e.is_note) continue;
        const at = tree.tokenLocation(0, e.token);
        try w.writer.print("{d}:{d}: ", .{ at.line + 1, at.column + 1 });
        try tree.renderError(e, &w.writer);
        try w.writer.writeByte('\n');
    }
    try result.appendSlice(gpa, w.written());
    return -@as(i32, @intCast(result.items.len));
}
