;;; card.el --- what a card asks of Emacs  -*- lexical-binding: t; -*-

(setq-default indent-tabs-mode nil)
(transient-mark-mode 1) ; off in batch Emacs, on in the one people use

(defun card-eval (source)
  "Evaluate every form in SOURCE. A vector of what each gives, stopping at an error."
  (let (out)
    (with-temp-buffer
      (insert source)
      (goto-char (point-min))
      (with-syntax-table emacs-lisp-mode-syntax-table
        (condition-case err
            (while (progn (forward-comment (buffer-size)) (not (eobp)))
              (let* ((start (point)) (form (read (current-buffer)))
                     (text (buffer-substring-no-properties start (point))))
                (push (condition-case e
                          (list :form text :value (let ((print-length 50)) (prin1-to-string (eval form t))))
                        (error (list :form text :error (error-message-string e))))
                      out)
                (when (plist-get (car out) :error) (goto-char (point-max)))))
          (error (push (list :form "" :error (error-message-string err)) out)))))
    (vconcat (nreverse out))))

(defun card-indent (source)
  "SOURCE indented by `emacs-lisp-mode', or the reader's complaint."
  (with-temp-buffer
    (insert source)
    (emacs-lisp-mode)
    (condition-case err
        (progn (check-parens)
               (let ((inhibit-message t)) (indent-region (point-min) (point-max)))
               (list :code (buffer-substring-no-properties (point-min) (point-max))))
      (error (list :problems (error-message-string err))))))

(defun card-keys (text mode keys)
  "Press KEYS, as in `kbd', in a fresh buffer holding TEXT in MODE. The bar | in TEXT is point.
Returns the buffer with point marked the same way, and the command each key sequence ran."
  (let ((buffer (generate-new-buffer "card")) (kill-ring nil) (ran nil) (problem nil))
    (unwind-protect
        (save-window-excursion
          (switch-to-buffer buffer)
          (insert text)
          (funcall (intern (or mode "fundamental-mode")))
          (goto-char (point-min))
          (when (search-forward "|" nil t) (delete-char -1))
          (setq buffer-undo-list nil)
          (let ((note (lambda ()
                        (when (and this-command (not (minibufferp)))
                          (push (list :keys (key-description (this-command-keys-vector))
                                      :command (if (symbolp this-command) (symbol-name this-command) "lambda"))
                                ran)))))
            (add-hook 'pre-command-hook note)
            (unwind-protect
                (condition-case err (execute-kbd-macro (kbd keys))
                  (error (setq problem (error-message-string err)))
                  (quit (setq problem "Quit")))
              (remove-hook 'pre-command-hook note)))
          (set-buffer buffer)
          (list :before (buffer-substring-no-properties (point-min) (point))
                :after (buffer-substring-no-properties (point) (point-max))
                :mark (if mark-active (mark))
                :ran (vconcat (nreverse ran))
                :searching (and (bound-and-true-p isearch-mode) t)
                :problem problem))
      (when (bound-and-true-p isearch-mode) (isearch-done t))
      (kill-buffer buffer))))
