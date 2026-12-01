{ config, pkgs, libs, lib, nixpkgs, ... }:
let
  noXKBgeomOverlay = self: super: {
    xorgproto = super.xorgproto.overrideAttrs (old: {
      postInstall = (old.postInstall or "") + ''
        rm -f $out/include/X11/extensions/XKBgeom.h
      '';
    });
    xorg = super.xorg // {
      xorgproto = super.xorg.xorgproto.overrideAttrs (old: {
        postInstall = (old.postInstall or "") + ''
          rm -f $out/include/X11/extensions/XKBgeom.h
        '';
      });
    };
  };
in {

  nixpkgs.overlays = [
    noXKBgeomOverlay

    (final: prev: {
      edencommon = prev.edencommon.overrideAttrs (old: {
        doCheck = false;
        cmakeFlags = (old.cmakeFlags or []) ++ [
          "-DBUILD_TESTING=OFF"
        ];
      });

      uvloop = prev.uvloop.overrideAttrs (_: {
        doCheck = false;
      });

      harfbuzz = prev.harfbuzz.overrideAttrs (old: {
        doCheck = false;
      });

geckodriver = prev.geckodriver.overrideAttrs (old: rec {
  version = "0.37.1";

  src = prev.fetchFromGitHub {
    owner = "mozilla";
    repo = "geckodriver";
    rev = "v${version}";
    hash = "sha256-LnfJmiV4SJpFBXDAJmwbHKv6RvO40e7/3Lm6Jc6YA40=";
  };

  cargoHash = "sha256-zNwlQ2CsDHQnFog59jKFAxVaNK0/8hUts6NRkFVKCGk=";

  cargoDeps = prev.rustPlatform.fetchCargoVendor {
    inherit src;
    name = "geckodriver-${version}-vendor";
    hash = cargoHash;
  };
});

    })
];

  # https://github.com/nix-community/nix-direnv#via-home-manager
  programs.direnv.enable = true;
  programs.direnv.nix-direnv.enable = true;

  nixpkgs.config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) [

  ];
  nixpkgs.config.allowUnsupportedSystem = true;
  nixpkgs.config.allowUnfree = true;
  nixpkgs.config.permittedInsecurePackages = [
    "python-2.7.18.12"
    "tmate-unstable-2022-08-07"
  ];

  home.packages = with pkgs; [
    mitmproxy
    gnused.out
    zopfli.dev
    gitleaks
    git-lfs
    tmate
    ack
    age
    act
    xz
    mkcert
    gettext
    lazygit
    nss.tools
    openspec
    zlib.dev
    zlib.out
    libjpeg.dev
    libjpeg.out
    openssl.dev
    openssl.out
    maven
    fop
    libxslt
    libffi.dev
    libffi.out
    libxcrypt
    libargon2
    cairo
    cairo.dev
    libxcb.dev
    libX11.out
    libX11.dev
    xorgproto
    pkg-config
    cmake
    tesseract
    ollama
    # mailsend  # currently not supported under M1
    haskellPackages.cryptohash-sha256
    libxml2.dev
    readline
    postgresql_16.dev
    postgresql_16.pg_config
    file
    ruby
    binutils
    jdk21.out
    coreutils
    ghostscript
    geckodriver
    poppler-utils
    qpdf
    texlive.combined.scheme-full
    swig
    zoxide
    imagemagick
    liberation_ttf
    rustc
    inetutils.out
    grunt-cli
    # mercurial
    zsh
    ctags
    # ios-deploy
    oh-my-zsh
    zsh-powerlevel10k
    zsh-syntax-highlighting
    zsh-history-substring-search
    # thefuck
    gnupg
    tmux
    wget
    bat
    bottom
    fzf
    (pkgs.pipx.overridePythonAttrs (old: {
      doCheck = false;
    }))
    sphinx

    # Requires a patched font
    # https://github.com/ryanoasis/nerd-fonts/blob/master/readme.md#patched-fonts
    tree
    # better du alternative
    dust
    awscli2
    graphviz
    git-crypt

    watchman

    yarn
    neovim
    python27
    python38
    python310
    python311
    python312
    python313
    python314
    jq
    cloc
    docker
    docker-compose
    # Nix VSC
    nixpkgs-fmt
    wkhtmltopdf
    _1password-cli
    # github cli
    gh
    # needed for headless chrome
    # chromium
  ];

  programs.tmux = {
    enable = true;
    clock24 = true;
  };

  programs.dircolors = {
    enable = true;
  };

  home.file.".local/bin/b".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/b";
  home.file.".local/bin/drop_testdb".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/drop_testdb.sh";
  home.file.".local/bin/uv_export".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/uv_export.sh";
  home.file.".local/bin/clean_repo".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/clean_repo.sh";
  home.file.".local/bin/restart_nginx".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/restart_nginx.sh";
  home.file.".local/bin/mvim".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/mvim";
  home.file.".local/bin/t".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/t";
  home.file.".local/bin/tf".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/tf";
  home.file.".local/bin/update_nix".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/update_nix";
  home.file.".local/bin/pdftk".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/pdftk";
  home.file.".git-templates/hooks/prepare-commit-msg".source = config.lib.file.mkOutOfStoreSymlink "/opt/nixpkgs/binaries/prepare-commit-msg";
  # home.file.".local/bin/wkhtmltopdf".source = config.lib.file.mkOutOfStoreSymlink "/nix/store/6cxvq1jvq35vb17n3cadxgxim81f6a6i-wkhtmltopdf-0.12.6-2/bin/wkhtmltopdf";
}
