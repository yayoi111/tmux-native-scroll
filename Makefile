.PHONY: test lint

test:
	python3 -m unittest discover -s tests -v

lint:
	bash -n scroll.sh
	zsh -n scroll.sh
	shellcheck native-scroll.tmux scroll.sh
