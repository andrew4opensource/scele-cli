---
icon: lucide/terminal-square
---

# `scele completion`

Print the shell completion script.

## Usage

``` bash
scele completion bash|zsh|fish
```

## Example

``` bash
echo 'eval "$(scele completion zsh)"' >> ~/.zshrc
```

## Output

A shell script on stdout. This is one of the few commands that does not print JSON.

## See also

[`schema`](schema.md)
