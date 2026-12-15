archive() {
    tar -czf "$2" -C "$(dirname "$1")" "$(basename "$1")"
}
