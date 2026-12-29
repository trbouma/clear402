"""Optional headless browser check. Requires Node, Playwright and Chrome."""

import asyncio
import os

import pytest
import test_session_page as page

case = page.case
setup = page.setup

BROWSER = r"""
const {chromium}=require(process.env.CLEAR402_PLAYWRIGHT || 'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
 const p=await browser.newPage({viewport:{width:375,height:800}});
 p.setDefaultTimeout(12000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.name));
 const url=process.argv[1];
 await p.route('**/*',r=>new URL(r.request().url()).origin===new URL(url).origin?r.continue():r.abort());
 const fit=async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await p.goto(url);
 await fit();
 await p.fill('#amount','100');
 await p.click('#generate');
 const rk=await p.inputValue('#rk'),sk=await p.inputValue('#sk');
 assert(/^rk-[a-f0-9]{64}$/.test(rk)&&/^sk-[a-f0-9]{64}$/.test(sk));
 assert(await p.isDisabled('#request'));
 await p.check('#saved');
 await p.click('#request');
 await p.waitForSelector('#qr');
 await fit();
 assert(await p.evaluate(()=>!localStorage.length&&!sessionStorage.length));
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.waitForSelector('#qr');
 console.log('ready');
 await p.waitForSelector('#settings');
 assert.equal(await p.innerText('#available'),'100');
 assert.equal(await p.inputValue('#sk'),'');
 assert(await p.isHidden('#qr'));
 assert(await p.evaluate(async sk=>(await fetch('/v1/models',{headers:{Authorization:'Bearer '+sk}})).ok,sk));
 await fit();
 await p.click('#close');
 await p.click('#approve');
 await p.waitForSelector('#token');
 assert((await p.inputValue('#token')).startsWith('cashub1'));
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.selectOption('#format','cashuB');
 await p.click('#collect');
 await p.waitForSelector('#token');
 assert((await p.inputValue('#token')).startsWith('cashuB'));
 assert.equal(await p.innerText('#total'),'100 Inference Credits');
 await fit();
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


@pytest.mark.asyncio
async def test_page(setup, case):
    async with page.start(setup, case) as client:
        proc = await asyncio.create_subprocess_exec(
            "node",
            "-e",
            BROWSER,
            str(client.make_url("/sessions")),
            env=os.environ.copy(),
            stdout=asyncio.subprocess.PIPE,
        )
        try:
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"ready\n"
            case.status = "PAID"
            assert await asyncio.wait_for(proc.wait(), 30) == 0
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        assert case.claims == 1 and len(case.keys) == 1
