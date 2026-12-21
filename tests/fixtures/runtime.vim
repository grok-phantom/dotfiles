set nomodeline noswapfile noundofile virtualedit=onemore
setlocal buftype=nofile bufhidden=wipe
call assert_equal(2, exists(':TagbarToggle'), 'Tagbar loaded')
call assert_equal(2, exists(':ALEInfo'), 'ALE loaded')
call assert_equal(1, exists('*fzf#wrap'), 'fzf main runtime loaded')
call assert_equal("needle\n", system('printf "needle\nother\n" | fzf --filter=needle'), 'fzf executable filter')
if !empty(v:errors)
  call writefile(v:errors, $VIM_SMOKE_RESULT)
  cquit 1
endif
call writefile(['PASS'], $VIM_SMOKE_RESULT)
qa!
